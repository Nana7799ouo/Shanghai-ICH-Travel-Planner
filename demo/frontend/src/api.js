import {reactive} from 'vue'
import {locale} from './i18n.js'
export const auth=reactive({user:null,token:typeof localStorage==='undefined'?'':localStorage.getItem('ent205_token')||''})
export function logout(){auth.token='';auth.user=null;try{if(typeof localStorage!=='undefined')localStorage.removeItem('ent205_token')}catch{/* storage may be unavailable */}}
export async function api(path,method='GET',body,extraHeaders){
 if(method.toUpperCase()==='GET'&&['/hotels','/venues','/admin/hotels','/admin/venues'].includes(path.split('?')[0])){const [route,search='']=path.split('?');const params=new URLSearchParams(search);params.set('language',locale.value);path=route+'?'+params.toString()}
 if(method.toUpperCase()==='POST'&&body&&(path==='/ai/venue-guide'||path==='/planner/sessions'||/^\/planner\/sessions\/[^/]+\/messages$/.test(path))) body={...body,language:locale.value}
 const controller=new AbortController(),timer=setTimeout(()=>controller.abort(),path.includes('/prices')?65000:240000)
 let response
 try{response=await fetch('/api'+path,{method,signal:controller.signal,headers:{'Content-Type':'application/json',...extraHeaders,...(auth.token?{Authorization:`Bearer ${auth.token}`}:{})},...(body!==undefined?{body:JSON.stringify(body)}:{})})}catch(e){throw Object.assign(new Error(e.name==='AbortError'?'服务响应超时，请稍后重试': '无法连接服务，请检查后端是否已启动'),{kind:e.name==='AbortError'?'timeout':'network'})}finally{clearTimeout(timer)}
 const data=await response.json().catch(()=>({message:'服务返回了无法读取的响应'}))
 if(!response.ok){if(response.status===401){logout(); window.dispatchEvent(new Event('auth-expired'))}const detail=Array.isArray(data.detail)?data.detail.map(x=>`${(x.loc||[]).filter(y=>y!=='body').join('.')}: ${x.msg}`).join('；'):data.detail;throw Object.assign(new Error(data.message||detail||`请求失败 (${response.status})`),{status:response.status})}
 return data.data??data
}
export function query(params){return '?'+new URLSearchParams(Object.entries(params).filter(([,v])=>v!==''&&v!=null)).toString()}
export function safeUrl(url){if(typeof url!=='string'||!url.trim())return '';try{const u=new URL(url,typeof location==='undefined'?'http://localhost':location.origin);return ['http:','https:'].includes(u.protocol)?u.href:''}catch{return ''}}
export function tomorrow(){const d=new Date();d.setDate(d.getDate()+1);return date(d)}
export function date(d){return `${d.getFullYear()}-${String(d.getMonth()+1).padStart(2,'0')}-${String(d.getDate()).padStart(2,'0')}`}
export function nextDay(value){const d=new Date(value+'T12:00:00');d.setDate(d.getDate()+1);return date(d)}
