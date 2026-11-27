import assert from 'node:assert/strict'
import {readGuideEvents,translateGuideText} from '../src/guideStream.js'
import {createGuideSession,GUIDE_TTL_MS,GUIDE_CACHE_PREFIX} from '../src/guideSession.js'
const storage=()=>{const data=new Map();return {getItem:k=>data.get(k)||null,setItem:(k,v)=>data.set(k,v),removeItem:k=>data.delete(k)}}
const cache=storage();let release,emit,aborted=false
const session=createGuideSession({account:'A',storage:cache,stream:async(body,{signal,onEvent})=>{emit=onEvent;signal.addEventListener('abort',()=>aborted=true);onEvent({type:'context',result:{language:'zh',status:'streaming',answer:'',citations:[]}});onEvent({type:'delta',text:'已生成的文化故事'});await new Promise(r=>release=r);onEvent({type:'complete',result:{language:'zh',status:'answered',answer:'完整文化故事',citations:[]}})}})
session.state.name='场馆';session.state.question='问题';const pending=session.start({language:'zh'});assert.equal(session.state.result.answer,'已生成的文化故事');assert.equal(session.state.busy,true)
// Route departure does not dispose the shared session; chunks keep arriving.
session.persist();emit({type:'delta',text:'，切页后继续生成'});assert(session.state.result.answer.includes('切页后继续生成'));assert(!aborted)
release();await pending;assert.equal(session.state.result.status,'answered')
const restored=createGuideSession({account:'A',storage:cache});assert.equal(restored.state.name,'场馆');assert.equal(restored.state.result.answer,'完整文化故事')
const other=createGuideSession({account:'B',storage:cache});assert.equal(other.state.result,null)
const expired=createGuideSession({account:'A',storage:cache,now:()=>Date.now()+GUIDE_TTL_MS+1000});assert.equal(expired.state.result,null)
session.persist();const value=JSON.parse(cache.getItem(GUIDE_CACHE_PREFIX+'A'));value.state.busy=true;value.state.result.status='streaming';cache.setItem(GUIDE_CACHE_PREFIX+'A',JSON.stringify(value));const interrupted=createGuideSession({account:'A',storage:cache});assert.equal(interrupted.state.busy,false);assert.equal(interrupted.state.result.status,'interrupted')
let late,finish
const stale=createGuideSession({account:'C',storage:cache,stream:async(body,{onEvent})=>{late=onEvent;await new Promise(r=>finish=r)}});const old=stale.start({language:'zh'});stale.invalidate();late({type:'delta',text:'旧回答不可覆盖'});finish();await old;assert.equal(stale.state.result,null)
const encoded=new TextEncoder().encode(': heartbeat\r\n\r\ndata: '+JSON.stringify({type:'delta',text:'中文流'})+'\r\n\r\ndata: '+JSON.stringify({type:'complete',result:{answer:'中文流'}})+'\r\n\r\n');const events=[];await readGuideEvents(new Response(new ReadableStream({start(c){for(let i=0;i<encoded.length;i+=2)c.enqueue(encoded.slice(i,i+2));c.close()}})),e=>events.push(e));assert.equal(events[0].text,'中文流');assert.equal(events.at(-1).type,'complete')
await assert.rejects(readGuideEvents(new Response('data: {"type":"delta","text":"partial"}\n\n'),()=>{}),/中断/)
let originals=[];const long='文化故事[L]。'.repeat(1800);const translated=await translateGuideText(long,'en',async texts=>{assert(texts[0].length<=2500);assert(!texts[0].endsWith('[L'));originals.push(texts[0]);return texts});assert.equal(originals.join(''),long);assert.equal(translated,long)
for(const s of [session,restored,other,expired,interrupted,stale])s.dispose()
console.log('Guide streaming/cache checks passed: live deltas, split UTF-8/SSE, interruption, route persistence, account isolation, TTL, stale suppression and long-answer translation.')
