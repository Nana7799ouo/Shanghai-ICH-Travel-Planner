import assert from 'node:assert/strict'
import {createServer} from 'vite'
import {createSSRApp,h} from 'vue'
import {renderToString} from 'vue/server-renderer'
const server=await createServer({server:{middlewareMode:true},appType:'custom'})
try{
 const {setLocale}=await server.ssrLoadModule('/src/i18n.js')
 const {default:PlanA}=await server.ssrLoadModule('/src/components/PlanA.vue')
 const available={status:'available',forecast_date:'2026-11-08',date_basis:'activity_date',fetched_at:'2026-11-06T12:34:00Z',daily:{weather_code:61,temp_min_c:0,temp_max_c:18,precipitation_probability_pct:70,precipitation_mm:4.5,wind_max_kmh:22},advisory_codes:['rain','storm','check_before_departure']}
 async function render(weather,language){setLocale(language);return renderToString(createSSRApp({render:()=>h(PlanA,{value:{schema_version:'plan-v1',sop_id:'A',sections:{},...(weather===undefined?{}:{weather})}})}))}
 for(const language of ['en','zh']){
  const html=await render(available,language)
  assert.ok(html.includes(language==='en'?'Weather forecast and travel advice':'天气预报与出行建议'))
  assert.ok(html.includes(language==='en'?'Slight rain':'小雨'))
  for(const value of ['0 °C','18 °C','70 %','4.5 mm','22 km/h','20:34','https://open-meteo.com/en/docs'])assert.ok(html.includes(value),value)
  assert.ok(html.indexOf('data-section="conditions"')<html.indexOf('data-section="weather"'))
  assert.ok(html.indexOf('data-section="weather"')<html.indexOf('data-section="timeline"'))
  assert.ok(html.includes(language==='en'?'Reduce outdoor time':'减少户外停留'))
  const reminder=language==='en'?'This is the forecast snapshot saved at generation time.':'这是生成时保存的天气快照'
  assert.equal(html.split(reminder).length-1,1)
  assert.ok((await render({...available,daily:{...available.daily,weather_code:97}},language)).includes(language==='en'?'Heavy thunderstorm':'强雷暴'))
  const missing=await render({...available,date_basis:'check_in',daily:{weather_code:null,temp_min_c:null,temp_max_c:null,precipitation_probability_pct:null,precipitation_mm:null,wind_max_kmh:null}},language)
  assert.ok(missing.includes(language==='en'?'Not available':'暂无'))
  assert.ok(!missing.includes('0 °C'))
  assert.ok(missing.includes(language==='en'?'provisional reference':'暂按入住日期参考'))
  for(const legacy of [null,undefined])assert.ok((await render(legacy,language)).includes(language==='en'?'No weather forecast was saved':'本方案未保存天气预报'))
  const statuses={out_of_range:['超出天气预报范围','outside the forecast range'],unavailable:['天气服务暂不可用','temporarily unavailable'],missing_date:['未提供可用日期','No usable date'],invalid_location:['酒店位置无法','hotel location cannot'],no_data:['暂无天气预报数据','No forecast data']}
  for(const [status,labels] of Object.entries(statuses)){
   const failure=await render({...available,status,daily:null},language)
   assert.ok(failure.includes(labels[language==='en'?1:0]),status)
   assert.ok(!failure.includes('18 °C'))
  }
 }
 console.log('Weather snapshot bilingual PlanA SSR checks passed.')
}finally{await server.close()}
