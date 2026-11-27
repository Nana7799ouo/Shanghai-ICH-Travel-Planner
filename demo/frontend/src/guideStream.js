import {auth,logout} from './api.js'
import {translateTexts} from './translationLayer.js'

export async function translateGuideText(text,target,translate=translateTexts){
 const chunks=[];let start=0
 while(start<text.length){let end=Math.min(start+2500,text.length);if(end<text.length){const boundary=Math.max(text.lastIndexOf('\n',end),text.lastIndexOf('。',end),text.lastIndexOf('. ',end));if(boundary>start+1000)end=boundary+1;const open=text.lastIndexOf('[',end-1),close=text.lastIndexOf(']',end-1);if(open>close&&open>start)end=open}chunks.push(text.slice(start,end));start=end}
 const translated=[];for(const chunk of chunks){const [value]=await translate([chunk],target,'output');translated.push(value)}return translated.join('')
}

export async function readGuideEvents(response,onEvent){
 const reader=response.body?.getReader();if(!reader)throw Error('服务没有返回可读取的讲解流')
 const decoder=new TextDecoder();let buffer='',terminal=false
 const frame=value=>{const data=value.split('\n').filter(line=>line.startsWith('data:')).map(line=>line.slice(5).trimStart()).join('\n');if(!data)return;const event=JSON.parse(data);if(['complete','error'].includes(event.type))terminal=true;onEvent(event)}
 try{while(true){const chunk=await reader.read();if(chunk.done)break;buffer+=decoder.decode(chunk.value,{stream:true});buffer=buffer.replace(/\r\n/g,'\n');let index;while((index=buffer.indexOf('\n\n'))>=0){frame(buffer.slice(0,index));buffer=buffer.slice(index+2)}}buffer+=decoder.decode();if(buffer.trim())frame(buffer);if(!terminal)throw Error('讲解连接中断，已接收的内容尚未完成，请重新生成')}finally{reader.releaseLock()}
}

export async function postGuideStream(body,{signal,onEvent}){
 const response=await fetch('/api/ai/venue-guide/stream',{method:'POST',signal,headers:{'Content-Type':'application/json',Accept:'text/event-stream',...(auth.token?{Authorization:'Bearer '+auth.token}:{})},body:JSON.stringify(body)})
 if(!response.ok){if(response.status===401){logout();window.dispatchEvent(new Event('auth-expired'))}const data=await response.json().catch(()=>({}));throw Error(data.message||data.detail||'讲解请求失败，请重试')}
 await readGuideEvents(response,onEvent)
}
