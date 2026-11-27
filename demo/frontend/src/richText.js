import {Marked} from 'marked'
import createDOMPurify from 'dompurify'

function escapeHtml(text){return text.replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;').replaceAll("'",'&#39;')}
export function createRichTextRenderer(window){
 const markdown=new Marked({gfm:true,breaks:true,renderer:{html({text}){return escapeHtml(text)}}})
 const purifier=createDOMPurify(window)
 purifier.addHook('afterSanitizeAttributes',node=>{
  if(node.tagName!=='A')return
  const href=node.getAttribute('href')||''
  try{const url=new URL(href);if(!['http:','https:'].includes(url.protocol))throw new Error('unsupported protocol');node.setAttribute('href',url.href);node.setAttribute('target','_blank');node.setAttribute('rel','noopener noreferrer')}catch{node.removeAttribute('href');node.removeAttribute('target');node.removeAttribute('rel')}
 })
 return text=>purifier.sanitize(markdown.parse(String(text||'')),{ALLOWED_TAGS:['p','br','strong','em','del','blockquote','ul','ol','li','h1','h2','h3','h4','h5','h6','hr','pre','code','table','thead','tbody','tr','th','td','a'],ALLOWED_ATTR:['href','title','target','rel'],ALLOW_DATA_ATTR:false,ALLOW_ARIA_ATTR:false})
}
