import {publicEvidence} from './visitorInformation.js'

export function planGuideBody(answer){
 let text=String(answer||'').replace(/\r\n/g,'\n').trim()
 const heading=/^#{1,3}\s*(?:文化背景|Cultural background)\s*$/im.exec(text)
 if(heading)text=text.slice(heading.index)
 const blocks=text.split(/\n\s*\n/)
 if(!heading)while(blocks.length&&/^(?:欢迎(?:来到|走进|光临)|Welcome\b|\*{0,2}(?:地址(?=[:：*\s]|$)|Address\b))/i.test(blocks[0]))blocks.shift()
 const invitation=/^(?:您还想|你还想|您如果愿意|你如果愿意|如果您愿意|如果你愿意|若您愿意|若你愿意|您想进一步|你想进一步|您想了解|你想了解|您更想|你更想|您希望了解|你希望了解|还有什么(?:想|希望)|Would you like\b|What (?:else )?would you like\b|Is there anything(?: else)?\b|May I ask\b|If you(?: would|’d|'d)? like\b|Let me know\b|Do you (?:have|want|prefer)\b|Are you (?:interested|planning)\b)/i
 while(blocks.length){const tail=blocks.at(-1).trim();if(!invitation.test(tail))break;const conditional=/^(?:您如果愿意|你如果愿意|如果您愿意|如果你愿意|若您愿意|若你愿意|If you)/i.test(tail);if(conditional&&!/我|\bI (?:can|could|would|will)\b|(?:let|tell|ask) me/i.test(tail))break;blocks.pop()}
 return blocks.join('\n\n').trim()
}

export function planGuideText(stop,evidence=[]){
 const intro=stop?.guide_introduction
 if(!intro)return ''
 const indices=new Map(publicEvidence(evidence).map((source,i)=>[source.id,i+1]))
 const answer=intro.status==='answered'?planGuideBody(intro.answer):String(intro.answer||'')
 return answer.replace(/\[([^\]\n]+)\](?!\()/g,(whole,id)=>{
  const index=indices.get(intro.citation_map?.[id])
  return index?`[${index}]`:whole
 })
}

export function remapPlanGuide(intro,map={}){
 if(!intro)return null
 return {...intro,citation_map:Object.fromEntries(Object.entries(intro.citation_map||{}).map(([key,value])=>[key,map[value]||value])),evidence_ids:(intro.evidence_ids||[]).map(id=>map[id]||id)}
}
