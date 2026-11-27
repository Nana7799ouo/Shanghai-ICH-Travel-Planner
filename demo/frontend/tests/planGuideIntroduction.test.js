import assert from 'node:assert/strict'
import {JSDOM} from 'jsdom'
import {createServer} from 'vite'
import {createSSRApp,h} from 'vue'
import {renderToString} from 'vue/server-renderer'
globalThis.window=new JSDOM('').window
const server=await createServer({server:{middlewareMode:true},appType:'custom'})
try{
 const {setLocale}=await server.ssrLoadModule('/src/i18n.js')
 const {default:Component}=await server.ssrLoadModule('/src/components/PlanVenueIntroduction.vue')
 const {planGuideText,planGuideBody}=await server.ssrLoadModule('/src/planGuideIntroduction.js')
 const {buildTripDocument}=await server.ssrLoadModule('/src/tripDocumentPresentation.js')
 const zhFramed='欢迎来到 **场馆**。\n\n**地址**：上海\n\n### 文化背景\n\n事实[LOCAL]。\n\n您如果愿意，我可以再帮您介绍。\n\n您还想了解什么？'
 assert.equal(planGuideBody(zhFramed),'### 文化背景\n\n事实[LOCAL]。')
 const practical="### Cultural background\n\nWhy is this craft special? Facts[LOCAL].\n\nIf you'd like to join a workshop, contact the venue yourself to verify this[LOCAL]."
 assert.equal(planGuideBody(practical),practical)
 assert.equal(planGuideBody('欢迎来到场馆。\n\n**地址**：上海\n\n正文[LOCAL]。\n\n您还想了解什么？'),'正文[LOCAL]。')
 const evidence=[{id:'E1',source_type:'web',title:'Web',url:'https://example.org',text:'Body'},{id:'G1',source_type:'local',title:'Local',url:'https://example.org/local',text:'Culture'}]
 for(const language of ['zh','en']){
  setLocale(language)
  const answer=language==='en'?'Welcome to **Venue**.\n\n### Cultural background\n'+('A local cultural story. '.repeat(160))+'[LOCAL]\n\nWould you like to know more?':'欢迎来到 **场馆**。\n\n### 文化背景\n'+('本地文化故事。'.repeat(160))+'[LOCAL]\n\n您还想了解什么？'
  const stop={venue_id:'V',cultural_intro:answer,guide_introduction:{venue_id:'V',status:'answered',answer,citation_map:{LOCAL:'G1'},evidence_ids:['G1']}}
  assert.equal(planGuideText(stop,evidence),planGuideBody(answer).replace('[LOCAL]','[2]'))
  const html=await renderToString(createSSRApp({render:()=>h(Component,{stop,evidence})}))
  assert.ok(!html.includes('Welcome to'));assert.ok(!html.includes('欢迎来到'));assert.ok(html.includes('<h3>'));assert.ok(html.includes('[2]'));assert.ok(!html.includes('[LOCAL]'))
  assert.ok(!html.includes(language==='en'?'Would you like to know more?':'您还想了解什么？'))
  const p={sections:{stop_cards:[{...stop,claim_ids:['C1'],activities:[]}]},evidence,claims:[{id:'C1',evidence_ids:['G1']}]}
  const trip=buildTripDocument({days:[{activity_date:'2026-11-11',proposal:p},{activity_date:'2026-11-12',proposal:p}]})
  assert.equal(trip.stop_cards.length,1);assert.equal(trip.stop_cards[0].guide_introduction.answer,answer)
  assert.equal(planGuideText(trip.stop_cards[0],trip.evidence),planGuideBody(answer).replace('[LOCAL]','[2]'))
  const unavailable={...stop,guide_introduction:{status:'unavailable',answer:language==='en'?'Guide unavailable.':'讲解未完成。'}}
  const failed=await renderToString(createSSRApp({render:()=>h(Component,{stop:unavailable,evidence})}))
  assert.ok(failed.includes('role="status"'));assert.ok(!failed.includes('rich-text'))
 }
 console.log('Plan guide: verbatim long bilingual Markdown, citation remapping, multi-day deduplication and explicit failure passed.')
}finally{await server.close();delete globalThis.window}
