import assert from 'node:assert/strict'
import {createServer} from 'vite'
import {createSSRApp,h} from 'vue'
import {renderToString} from 'vue/server-renderer'
const server=await createServer({server:{middlewareMode:true},appType:'custom'})
try{
 const {setLocale}=await server.ssrLoadModule('/src/i18n.js')
 const {planTitle}=await server.ssrLoadModule('/src/planTitle.js')
 const {default:Plan}=await server.ssrLoadModule('/src/components/MultiDayPlan.vue')
 const {stepLabel,stepMetrics}=await server.ssrLoadModule('/src/routingPresentation.js')
 const requirements={check_in:'2026-11-11',check_out:'2026-11-13',days:[{interests:['Tea']},{interests:['Tea','Theatre']}]}
 setLocale('en');assert.equal(planTitle({requirements}),'11.11-11.13 Tea, Theatre | Heritage travel plan')
 const leg={names_en:{'一号线':'Line 1','二号线':'Line 2','甲站':'A station','乙站':'B station','乙二站':'B2 station','丙站':'C station'},steps:[{kind:'walk',distance_m:300,duration_seconds:240},{kind:'transit',name:'一号线',from_name:'甲站',to_name:'乙站'},{kind:'walk',distance_m:80,duration_seconds:null},{kind:'transit',name:'二号线',from_name:'乙二站',to_name:'丙站'},{kind:'walk',distance_m:120,duration_seconds:180}]}
 assert.equal(stepLabel(leg.steps[0],0,leg),'Walk to A station')
 assert.equal(stepLabel(leg.steps[2],2,leg),'Walk to transfer: B station → B2 station')
 assert.ok(stepLabel(leg.steps[3],3,leg).includes('Transfer to Line 2'))
 assert.equal(stepMetrics(leg.steps[2]),'80 m · time not supplied')
 for(const language of ['en','zh']){
  setLocale(language)
  const value={schema_version:'trip-v1',language,requirements,days:[],document:{schema_version:'trip-document-v1',summary:{},trip_conditions:{},timeline:[],stop_cards:[],departure:{checks:['Refresh navigation and check service hours, transfers and walking connections.'],alternatives:[]},evidence:[{id:'E1',title:'Source title',source_type:'local',text:'Detailed source body',url:'https://example.org'}]}}
  const html=await renderToString(createSSRApp({render:()=>h(Plan,{value})}))
  assert.ok(html.includes('11.11-11.13'))
  assert.match(html,/class="source-details"[^>]*><summary/)
  assert.ok(!/class="source-details"[^>]*\bopen\b/.test(html),'sources must be closed by default')
  assert.ok(html.includes(language==='en'?'View sources and full excerpts':'查看来源与详细摘录'))
 }
 console.log('Planner output: bilingual titles, transfer walks, missing step times and collapsed sources passed.')
}finally{await server.close()}
