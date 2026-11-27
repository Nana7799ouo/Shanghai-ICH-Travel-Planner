import assert from 'node:assert/strict'
import {createServer} from 'vite'
import {createSSRApp,h} from 'vue'
import {renderToString} from 'vue/server-renderer'
const server=await createServer({server:{middlewareMode:true},appType:'custom'})
try{
 const {setLocale}=await server.ssrLoadModule('/src/i18n.js')
 const {default:HotelPriceOptions}=await server.ssrLoadModule('/src/components/HotelPriceOptions.vue')
 const value={status:'unavailable',reason_code:'no_bookable_rates',rooms:[],combinations:[],message:'所选日期官网房型均标记为不可预订，暂无可预订报价；不是接口故障，请调整日期或打开官网核实。',sources:[{url:'https://hotel.bestwehotel.com/HotelDetail?hotelId=JJ60197'}]}
 for(const lang of ['zh','en']){
  setLocale(lang)
  const html=await renderToString(createSSRApp({render:()=>h(HotelPriceOptions,{value})}))
  assert.ok(html.includes(lang==='en'?'unavailable for booking':'均标记为不可预订'))
  assert.ok(html.includes('https://hotel.bestwehotel.com/HotelDetail?hotelId=JJ60197'))
  assert.ok(!html.includes('119 CNY'))
  assert.ok(!html.includes('room-combination'))
 }
 console.log('Unbookable official quotes remain excluded with bilingual explanation and source link.')
}finally{await server.close()}
