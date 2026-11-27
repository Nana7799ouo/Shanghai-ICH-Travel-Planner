import {reactive,watch} from 'vue'
import {auth} from './api.js'
import {postGuideStream} from './guideStream.js'
import {NAVIGATION_CACHE_TTL_MS,tabStorage as browserStorage} from './navigationCache.js'

export const GUIDE_TTL_MS=NAVIGATION_CACHE_TTL_MS
export const GUIDE_CACHE_PREFIX='ent205_guide_session_v2:'
const sessions=new Map()
const blank=()=>({name:'',question:'',selected:'',chosenVenue:null,result:null,busy:false,error:'',phase:'idle',translatedAnswer:'',translationLanguage:'',translationError:false,translationPending:false})

export function createGuideSession({account,storage=browserStorage(),now=Date.now,stream=postGuideStream,ttl=GUIDE_TTL_MS}={}){
 const key=GUIDE_CACHE_PREFIX+account;let saved=null
 try{const value=JSON.parse(storage?.getItem(key)||'null');if(value?.version===2&&value.account===account&&value.expiresAt>now()&&typeof value.state?.name==='string')saved=value.state;else storage?.removeItem(key)}catch{/* invalid or unavailable cache */}
 const state=reactive({...blank(),...(saved||{})});let version=0,controller=null,persistTimer=null,expiresAt=now()+ttl,closed=false
 if(state.busy||state.result?.status==='streaming'){state.busy=false;state.phase='interrupted';state.error='上次讲解未完成，请重新生成';if(state.result)state.result={...state.result,status:'interrupted'}}
 state.translationPending=false
 function persist(){if(closed||!account)return;expiresAt=now()+ttl;try{storage?.setItem(key,JSON.stringify({version:2,account,expiresAt,state:{...state,busy:state.busy,translationPending:false}}))}catch{/* in-memory navigation cache remains usable */}}
 function schedule(){if(!persistTimer)persistTimer=setTimeout(()=>{persistTimer=null;persist()},300)}
 function invalidate(){version++;controller?.abort();controller=null;state.busy=false;state.phase='idle';state.result=null;state.error='';state.translatedAnswer='';state.translationLanguage='';state.translationError=false;state.translationPending=false;schedule()}
 function clear(){invalidate();Object.assign(state,blank());try{storage?.removeItem(key)}catch{/* optional storage */}}
 function dispose(){closed=true;version++;controller?.abort();if(persistTimer)clearTimeout(persistTimer);Object.assign(state,blank());try{storage?.removeItem(key)}catch{/* optional storage */}}
 async function start(body){
  if(state.busy)return
  const id=++version;controller=new AbortController();const active=controller
  state.busy=true;state.error='';state.phase='retrieving';state.result=null;state.translatedAnswer='';state.translationLanguage='';state.translationPending=false;state.translationError=false;persist()
  const timer=setTimeout(()=>active.abort(),480000)
  try{
   await stream(body,{signal:active.signal,onEvent:event=>{
    if(closed||id!==version)return
    if(event.type==='status')state.phase=event.stage
    if(event.type==='context')state.result=event.result
    if(event.type==='reset'){state.phase=event.stage;if(state.result)state.result={...state.result,answer:'',status:'streaming'}}
    if(event.type==='delta'){state.phase='generating';if(!state.result)state.result={language:body.language,status:'streaming',answer:'',citations:[]};state.result.answer+=event.text}
    if(event.type==='complete'){state.result=event.result;state.busy=false;state.phase='complete'}
    if(event.type==='error'){state.error=event.message;state.busy=false;state.phase='interrupted';if(state.result)state.result={...state.result,status:'interrupted'}}
    schedule()
   }})
  }catch(error){if(!closed&&id===version){state.error=active.signal.aborted?'讲解连接超时，已接收的内容尚未完成，请重新生成':error.message;state.phase='interrupted';if(state.result)state.result={...state.result,status:'interrupted'}}}
  finally{clearTimeout(timer);if(!closed&&id===version){state.busy=false;controller=null;persist()}}
 }
 return {state,start,invalidate,clear,dispose,persist,schedule,get version(){return version},get expired(){return now()>=expiresAt}}
}

export function getGuideSession(){
 const account=String(auth.user?.id||auth.user?.username||'')
 let session=sessions.get(account)
 if(session?.expired){session.dispose();sessions.delete(account);session=null}
 if(!session){session=createGuideSession({account});sessions.set(account,session)}
 return session
}

export function clearGuideSessions(){
 for(const session of sessions.values())session.dispose();sessions.clear()
 const storage=browserStorage();if(!storage)return
 try{for(let i=storage.length-1;i>=0;i--){const key=storage.key(i);if(key?.startsWith(GUIDE_CACHE_PREFIX))storage.removeItem(key)}}catch{/* optional storage */}
}
watch(()=>auth.token,(value,old)=>{if(!value||old&&value!==old)clearGuideSessions()},{flush:'sync'})
