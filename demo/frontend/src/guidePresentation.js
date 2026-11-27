export function sourceLabel(source){return source==='local'?t('本地知识库'):source==='web'?t('联网资料'):t('资料来源')}
export function sourceExcerpt(text,limit=150){const chars=Array.from(String(text||''));return chars.slice(0,limit).join('')+(chars.length>limit?'…':'')}
export function retrievalNotice(result){
 if(result?.status!=='answered')return ''
 const r=result.retrieval||{}
 if(r.local==='ok'&&r.web!=='ok')return t('联网资料暂未取得，本次依据本地资料。')
 if(r.web==='ok'&&r.local!=='ok')return t('本地资料暂未取得，本次依据联网资料。')
 return ''
}
export function mapGuideCitations(answer,citations=[]){
 const indices=new Map(citations.map((c,i)=>[c.id==null?null:String(c.id),i+1]).filter(([id])=>id!==null))
 return String(answer||'').replace(/\[([^\]\n]+)\](?!\()/g,(whole,id)=>indices.has(id)?`[${indices.get(id)}]`:whole)
}
export function createGuideRequestGate(){let version=0,alive=true;return {begin:()=>++version,current:id=>alive&&id===version,invalidate:()=>{version++},dispose:()=>{alive=false;version++}}}
import {t} from './i18n.js'
