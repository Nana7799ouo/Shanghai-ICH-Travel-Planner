import assert from 'node:assert/strict'
globalThis.localStorage={getItem:()=>null}
globalThis.location={origin:'http://127.0.0.1:5174'}
const {priceConditions,priceScope,checkedTime,priceSources,combinationTotal}=await import('../src/pricePresentation.js')
const text=priceConditions({maximum_guests:2,breakfast_count:0,cancellation:'<p>入住前一天可取消</p>',occupancy_note:'最终政策请官网确认',payment_required:1,rate_code:'INTERNAL_RATE',tax_state:0,nights:2})
assert(text.includes('早餐数量：0'))
assert(text.includes('入住 2 晚'))
assert(text.includes('付款要求需官网确认'))
assert(!text.includes('INTERNAL_RATE'))
assert(!text.includes('[object Object]'))
assert(!text.includes('<p>'))
assert(priceScope({nights:2}).includes('多晚均价或总价口径尚未核实'))
assert(checkedTime('2026-10-22T12:00:00Z').includes('20:00:00'))
assert.equal(priceSources({sources:[{url:'https://hotel.test/HotelDetail?id=1'},{url:'https://hotel.test/api/prices'}],rooms:[{source_url:'https://hotel.test/HotelDetail?id=1'}]}).length,1)
assert.ok(combinationTotal({stay_total:600,currency:'CNY',quote_unit:'display_unit_unknown',pricing_basis:'reference_quoted_unit_sum'}).includes('暂不能计算'))
assert.equal(combinationTotal({stay_total:300,currency:'CNY',quote_unit:'room_night',pricing_basis:'reference_quoted_unit_sum'}),'入住参考总价：300 CNY')
console.log('Price presentation checks passed.')
