// Transport adapter around the installed MCP dispatch. Credentials remain owned
// by that server; this file never reads a key, a key file or an auth header.
import {createInterface} from 'node:readline'
import {pathToFileURL,fileURLToPath} from 'node:url'
import path from 'node:path'

export async function consumeChatStream(response,onDelta){
  const reader=response.body.getReader(),decoder=new TextDecoder();let buffer='',done=false,finish=null,model='deepseek-flash',count=0
  function event(frame){
    const data=frame.split('\n').filter(l=>l.startsWith('data:')).map(l=>l.slice(5).trimStart()).join('\n')
    if(!data)return
    if(data.trim()==='[DONE]'){done=true;return}
    const value=JSON.parse(data);model=value.model||model
    for(const choice of value.choices||[]){
      if(choice.index!==0)continue
      if(typeof choice.delta?.content==='string'&&choice.delta.content){onDelta(choice.delta.content);count++}
      if(choice.finish_reason)finish=choice.finish_reason
    }
  }
  try{
    while(true){const chunk=await reader.read();if(chunk.done)break;buffer+=decoder.decode(chunk.value,{stream:true});buffer=buffer.replace(/\r\n/g,'\n');let index;while((index=buffer.indexOf('\n\n'))>=0){event(buffer.slice(0,index));buffer=buffer.slice(index+2)}}
    buffer+=decoder.decode();if(buffer.trim())event(buffer)
    if(!done||finish!=='stop'||!count)throw new Error('DeepSeek stream did not finish completely.')
    return {model,choices:[{message:{role:'assistant',content:'Streaming content delivered through progress notifications.'},finish_reason:finish}]}
  }finally{reader.releaseLock()}
}

export async function run(request,dispatch,fetcher=fetch,send=()=>{}){
  if(request.method!=='tools/call'||request.params?.name!=='deepseek_chat')throw new Error('Only chat streaming is supported.')
  let progress=0
  return dispatch(request,{fetcher:async(url,init)=>{
    if(url!=='https://api.deepseek.com/chat/completions')throw new Error('Unexpected upstream endpoint.')
    const body=JSON.parse(init.body)
    const response=await fetcher(url,{...init,body:JSON.stringify({...body,stream:true,thinking:{type:'disabled'},max_tokens:32768})})
    if(!response.ok)return response
    const data=await consumeChatStream(response,text=>send({jsonrpc:'2.0',method:'notifications/progress',params:{progressToken:request.id,progress:++progress,message:JSON.stringify({type:'delta',text})}}))
    return new Response(JSON.stringify(data),{headers:{'Content-Type':'application/json'}})
  }})
}

if(process.argv[1]&&path.resolve(process.argv[1])===fileURLToPath(import.meta.url)){
  const server=process.env.ENT205_MCP_SERVER||fileURLToPath(new URL('./deepseek-public.mjs',import.meta.url))
  const {dispatch}=await import(pathToFileURL(server).href)
  const send=value=>process.stdout.write(JSON.stringify(value)+'\n')
  createInterface({input:process.stdin,crlfDelay:Infinity}).on('line',async line=>{
    let request;try{request=JSON.parse(line);const result=await run(request,dispatch,fetch,send);send({jsonrpc:'2.0',id:request.id,result})}
    catch{send({jsonrpc:'2.0',id:request?.id??null,result:{isError:true,content:[{type:'text',text:'DeepSeek streaming transport failed.'}]}})}
  })
}
