import assert from 'node:assert/strict'
import {readFile} from 'node:fs/promises'

const values = new Map()
globalThis.localStorage = { getItem: key => values.get(key) ?? null, setItem: (key, value) => values.set(key, value), removeItem: key => values.delete(key) }
const {setLocale} = await import('../src/i18n.js')
const {ensureResourceTexts,resourceText,resourceStatus} = await import('../src/resourceI18n.js')
const resourceCacheKey='ent205_resource_i18n_v1'
const englishResource=text=>({'上海酒店':'Shanghai hotel','华漕路59号':'59 Huacao Road'}[text]||`English venue ${text.match(/\d+/)?.[0]||'name'}`)

setLocale('en')
let releaseFirst
const calls=[]
globalThis.fetch=(url,options={})=>{
  const body=JSON.parse(options.body)
  calls.push({url,body})
  if(calls.length===1)return new Promise(resolve=>{releaseFirst=resolve})
  return Promise.resolve({ok:true,status:200,json:async()=>({code:200,data:{target:'en',texts:body.texts.map(englishResource)}})})
}

const first=ensureResourceTexts(['上海酒店','上海酒店','华漕路59号'])
assert.equal(resourceStatus('上海酒店'),'pending')
assert.equal(resourceText('上海酒店'),'上海酒店')
const concurrent=ensureResourceTexts(['上海酒店'])
await Promise.resolve()
assert.equal(calls.length,1,'parallel pages share an in-flight resource translation')
assert.deepEqual(calls[0].body.texts,['上海酒店','华漕路59号'])
assert.equal(calls[0].url,'/api/i18n/translate')
assert.ok(!JSON.stringify(calls[0].body).includes('hotel-id'), 'resource endpoint receives no record IDs')
releaseFirst({ok:true,status:200,json:async()=>({code:200,data:{target:'en',texts:['Shanghai hotel','59 Huacao Road']}})})
await Promise.all([first,concurrent])
assert.equal(resourceStatus('上海酒店'),'ready')
assert.equal(resourceText('上海酒店'),'Shanghai hotel')
assert.equal(resourceText('华漕路59号'),'59 Huacao Road')
const saved=JSON.parse(values.get(resourceCacheKey))
assert.deepEqual(saved,[['上海酒店','Shanghai hotel'],['华漕路59号','59 Huacao Road']])
const reloaded=await import('../src/resourceI18n.js?restore-check=1')
const callsBeforeRestore=calls.length
await reloaded.ensureResourceTexts(['上海酒店'])
assert.equal(reloaded.resourceText('上海酒店'),'Shanghai hotel','ready public translations survive a page reload')
assert.equal(calls.length,callsBeforeRestore,'restored translations do not incur another request')

setLocale('zh')
assert.equal(resourceText('上海酒店'),'上海酒店','Chinese mode restores the canonical resource')

setLocale('en')
globalThis.fetch=async(url,options)=>({ok:false,status:503,json:async()=>({})})
const failed=await ensureResourceTexts(['失败场馆'])
assert.deepEqual(failed.failed,['失败场馆'])
assert.equal(resourceStatus('失败场馆'),'failed')
assert.equal(resourceText('失败场馆'),'失败场馆','failure keeps canonical Chinese instead of claiming English')
assert.ok(!JSON.stringify(JSON.parse(values.get(resourceCacheKey))).includes('失败场馆'),'failed resources are not persisted')

let failCalls=0
globalThis.fetch=async()=>{failCalls++;return {ok:false,status:503,json:async()=>({})}}
const one=ensureResourceTexts(['并发失败资源'])
const two=ensureResourceTexts(['并发失败资源'])
const [oneResult,twoResult]=await Promise.all([one,two])
assert.deepEqual(oneResult.failed,['并发失败资源'])
assert.deepEqual(twoResult.failed,['并发失败资源'],'in-flight failure is reported to every caller')
assert.equal(failCalls,1)

globalThis.fetch=async(url,options)=>{const body=JSON.parse(options.body);return {ok:true,status:200,json:async()=>({code:200,data:{target:'en',texts:body.texts}})}}
const untranslated=await ensureResourceTexts(['未翻译的馆名'])
assert.deepEqual(untranslated.failed,['未翻译的馆名'],'Chinese output is rejected instead of cached as English')
assert.equal(resourceStatus('未翻译的馆名'),'failed')
let retryCount=0
globalThis.fetch=async(url,options)=>{retryCount++;const body=JSON.parse(options.body);return {ok:true,status:200,json:async()=>({code:200,data:{target:'en',texts:body.texts.map(()=>"Shanghai heritage venue")}})}}
assert.deepEqual((await ensureResourceTexts(['失败场馆'])).failed,[],'a failed resource is retried by a later page load')
assert.equal(retryCount,1)
assert.equal(resourceText('失败场馆'),'Shanghai heritage venue')

let cacheCalls=0
globalThis.fetch=async(url,options)=>{cacheCalls++;const body=JSON.parse(options.body);return {ok:true,status:200,json:async()=>({code:200,data:{target:'en',texts:body.texts.map(englishResource)}})}}
const many=Array.from({length:1600},(_,index)=>`测试场馆${index}`)
const cached=await ensureResourceTexts(many)
assert.equal(cached.failed.length,0)
assert.equal(resourceStatus(many.at(-1)),'ready')
assert.equal(resourceStatus(many[0]),'idle','bounded cache evicts old resource translations')
assert.ok(cacheCalls>1,'resource lists are split into bounded batches')
const persisted=JSON.parse(values.get(resourceCacheKey))
assert.ok(persisted.length<=1500,'persistent cache is capped at 1500 entries')
assert.ok(persisted.every(([canonical,english])=>!/[\u3400-\u9fff]/.test(english)),'only English-ready public text is persisted')

setLocale('zh')
const venueSource = await readFile(new URL('../src/views/VenueCatalogue.vue', import.meta.url), 'utf8')
assert.match(venueSource, /query:\{name:row\.name,id:row\.id\}/, 'venue guide link keeps canonical name and ID')
assert.match(venueSource, /resourceText\(row\.name\)/, 'venue cards render the translated display name')
assert.match(venueSource, /resourceText\(row\.address\)/, 'venue cards render the translated display address')
const hotelCardSource = await readFile(new URL('../src/components/HotelSearchCard.vue', import.meta.url), 'utf8')
assert.match(hotelCardSource, /resourceRecordText\(hotel,'name'\)/, 'hotel cards render the translated display name')
assert.match(hotelCardSource, /resourceRecordText\(hotel,'address'\)/, 'hotel cards render the translated display address')
const guideSource = await readFile(new URL('../src/views/Guide.vue', import.meta.url), 'utf8')
assert.match(guideSource, /:model-value="displayedVenueName"/, 'guide displays a translated linked venue name')
// Canonical request IDs are checked through the streaming session and browser flow.
console.log('resource translation checks passed')
const {resourceRecordText}=await import('../src/resourceI18n.js')
const records=JSON.parse(await readFile(new URL('../src/resourceRecords.v1.json',import.meta.url),'utf8'))
const [hotelId,hotel]=Object.entries(records)[0]
const canonical={language:'en',hotel:{id:hotelId,name:hotel.name_en,address:hotel.address_en},sections:{stop_cards:[{venue_id:hotelId,name:hotel.name_en,address:hotel.address_en}]}}
const snapshot=JSON.stringify(canonical),display=structuredClone(canonical)
setLocale('zh')
for(const record of [display.hotel,...display.sections.stop_cards])for(const key of ['name','address'])record[key]=resourceRecordText(record,key)
assert.equal(display.hotel.name,hotel.name)
assert.equal(display.hotel.address,hotel.address)
assert.equal(display.sections.stop_cards[0].name,hotel.name)
assert.equal(display.sections.stop_cards[0].venue_id,hotelId)
assert.equal(JSON.stringify(canonical),snapshot)
setLocale('en')
assert.equal(resourceRecordText(canonical.hotel,'name'),hotel.name_en)
