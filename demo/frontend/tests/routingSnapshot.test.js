import assert from 'node:assert/strict'
import {createServer} from 'vite'
import {createSSRApp,h} from 'vue'
import {renderToString} from 'vue/server-renderer'
import {transitSubtotal} from '../src/routingPresentation.js'
const server=await createServer({server:{middlewareMode:true},appType:'custom'})
try{
 const {setLocale}=await server.ssrLoadModule('/src/i18n.js')
 const {default:PlanA}=await server.ssrLoadModule('/src/components/PlanA.vue')
 const routing={status:'available',mode:'public_transit',source_name:'AMap',source_url:'https://lbs.amap.com/api/webservice/guide/api/direction',fetched_at:'2026-11-06T12:34:00Z',legs:[{from_id:'H',to_id:'V',status:'available',distance_m:2500,duration_seconds:795,transit_lines:['2号线'],cost:{transit_fare_cny:0}}]}
 const plan={hotel:{id:'H',name:'Hotel'},sections:{trip_conditions:{participants:3},stop_cards:[{venue_id:'V',name:'Venue'}],time_check:{known_minutes:120,budget_minutes:90,fits_time_budget:false},timeline:[{type:'travel',duration_status:'route_queried',duration_minutes:15}]},routing}
 async function render(value,lang){setLocale(lang);return renderToString(createSSRApp({render:()=>h(PlanA,{value})}))}
 assert.equal(transitSubtotal(routing,3),0)
 for(const lang of ['en','zh']){
  const html=await render(plan,lang)
  for(const text of ['2.5 km',(lang==='en'?'about 14 min':'约14 分钟'),'0 CNY','2号线','Hotel → Venue','20:34'])assert.ok(html.includes(text),text)
  assert.ok(html.includes(lang==='en'?'including retrieved travel':'含已获取交通'))
  assert.ok(html.includes(lang==='en'?'Route reference checked':'已查询路线参考'))
  if(lang==='en')assert.ok(!html.includes('已查询路线参考'))
  assert.ok(html.includes(lang==='en'?'exceeds the available time':'超出时间预算'))
  assert.ok(!html.includes('交通另计'))
  const partial=structuredClone(plan);partial.routing.status='partial';partial.routing.legs.push({from_id:'V',to_id:'H',status:'no_route',distance_m:null,duration_seconds:null,cost:{transit_fare_cny:null}});partial.sections.time_check.unknown_segments=['return'];
  const part=await render(partial,lang)
  assert.ok(part.includes(lang==='en'?'Missing leg fares are excluded':'缺失路段费用未计入'))
  assert.ok(part.includes(lang==='en'?'Some travel times remain unknown':'仍有交通时间未知'))
  assert.equal(transitSubtotal(partial.routing,3),0)
  for(const status of ['missing_key','invalid_key','quota_exceeded','no_route','invalid_location','mode_required','unavailable']){
   const failed=await render({...plan,routing:{...routing,status,legs:[]}},lang)
   assert.ok(failed.includes('data-routing="routes"'))
  }
  const taxi=await render({...plan,routing:{...routing,mode:'taxi'}},lang)
  assert.ok(taxi.includes(lang==='en'?'no group total':'不计算团体总价'))
  const driving=await render({...plan,routing:{...routing,mode:'driving'}},lang)
  assert.ok(driving.includes(lang==='en'?'Excludes fuel and parking':'不含油费与停车费'))
  const walk=await render({...plan,routing:{...routing,mode:'walk'}},lang)
  assert.ok(walk.includes(lang==='en'?'No transport fare is provided for walking':'步行未提供交通费用'))
  assert.ok(html.includes(lang==='en'?'not forecasts for a future activity date':'并非未来活动日期的交通预测'))
  const legacy=await render({...plan,routing:null},lang)
  assert.ok(!legacy.includes('data-routing="routes"'))
 }
 console.log('Routing bilingual PlanA SSR checks passed.')
}finally{await server.close()}
