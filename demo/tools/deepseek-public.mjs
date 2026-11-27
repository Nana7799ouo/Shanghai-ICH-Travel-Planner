// Self-contained DeepSeek transport. The caller supplies its own API key.
import {createInterface} from 'node:readline'
import {fileURLToPath} from 'node:url'
import path from 'node:path'
export async function dispatch(request,{fetcher=fetch}={}){
  const a=request.params?.arguments
  if(request.method!=='tools/call'||request.params?.name!=='deepseek_chat'||!a)throw new Error('Unsupported request')
  const key=process.env.DEEPSEEK_API_KEY
  if(!key)throw new Error('Configure DEEPSEEK_API_KEY in the local .env file')
  const response=await fetcher('https://api.deepseek.com/chat/completions',{
    method:'POST',headers:{'Content-Type':'application/json',Authorization:`Bearer ${key}`},
    body:JSON.stringify({model:process.env.ENT205_DEEPSEEK_MODEL||'deepseek-flash',messages:[{role:'system',content:a.system||''},{role:'user',content:a.prompt||''}],max_tokens:a.max_tokens||8192,thinking:{type:'disabled'}}),signal:AbortSignal.timeout(180000)
  })
  if(!response.ok)throw new Error(`DeepSeek HTTP ${response.status}`)
  const result=await response.json(),choice=result.choices?.[0]
  if(!choice?.message?.content||choice.finish_reason!=='stop')throw new Error('Incomplete DeepSeek response')
  return {content:[{type:'text',text:JSON.stringify({message:choice.message,finish_reason:choice.finish_reason})}]}
}
if(process.argv[1]&&path.resolve(process.argv[1])===fileURLToPath(import.meta.url)){
  createInterface({input:process.stdin,crlfDelay:Infinity}).on('line',async line=>{
    let request
    try{request=JSON.parse(line);process.stdout.write(JSON.stringify({jsonrpc:'2.0',id:request.id,result:await dispatch(request)})+'\n')}
    catch{process.stdout.write(JSON.stringify({jsonrpc:'2.0',id:request?.id??null,result:{isError:true,content:[{type:'text',text:'DeepSeek unavailable. Check local API key, quota and connection.'}]}})+'\n')}
  })
}
