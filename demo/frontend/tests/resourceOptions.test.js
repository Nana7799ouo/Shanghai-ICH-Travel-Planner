import assert from 'node:assert/strict'
import {matchesResource,filterHotelOptions,hotelDistrictOptions,hotelAfterDistrictChange,fetchResourceOptions} from '../src/resourceOptions.js'
import {nextDay,tomorrow} from '../src/api.js'
import {hotelMapPoint,hotelPlanQuery,hotelStayError,hotelsByVenue,officialHotelSearch} from '../src/hotelSearch.js'

const venues=[{id:'test-v1',name:'上海茶文化馆',name_en:'Shanghai Tea Culture Museum',address:'黄浦区人民路1号'},
  {id:'test-v2',name:'上海茶文化馆',name_en:'Shanghai Tea Culture Museum',address:'徐汇区人民路2号'}]
assert(matchesResource(venues[0],'茶文化'))
assert(matchesResource(venues[0],'ＴＥＡ museum'))
assert(!matchesResource(venues[0],'人民路')) // Venue suggestions match names, not unrelated address words.
assert.equal(venues.filter(row=>matchesResource(row,'茶文化')).length,2) // Same names keep distinct IDs.
assert(!matchesResource(venues[0],'Tea pottery'))
assert(matchesResource(venues[0],''))

const hotels=[{id:'A',name:'锦江之星酒店',name_en:'Jinjiang Inn',district:'黄浦区',address:'人民路1号'},
 {id:'B',name:'锦江之星酒店',name_en:'Jinjiang Inn',district:'徐汇区',address:'文化路2号'},
 {id:'C',name:'其他酒店',name_en:'Other Hotel',district:'黄浦区'}]
assert.deepEqual(filterHotelOptions(hotels,'','inn').map(row=>row.id),['A','B'])
assert.deepEqual(filterHotelOptions(hotels,'徐汇区','锦江').map(row=>row.id),['B'])
assert.deepEqual(filterHotelOptions(hotels,'徐汇区','人民路'),[])
assert.deepEqual(filterHotelOptions(hotels,'','人民路').map(row=>row.id),['A'])
assert.deepEqual(filterHotelOptions(hotels,'黄浦区','').map(row=>row.id),['A','C'])
assert.equal(hotelAfterDistrictChange(hotels,'A','徐汇区'),'')
assert.equal(hotelAfterDistrictChange(hotels,'A','黄浦区'),'A')
assert.equal(hotelAfterDistrictChange(hotels,'A',''),'A')
assert.equal(hotelDistrictOptions(hotels).find(row=>row.id==='黄浦区').count,2)

const stay={check_in:tomorrow(),check_out:nextDay(tomorrow()),adults:3}
assert.deepEqual(hotelPlanQuery({hotel_id:'A',...stay,adults:'3'}),{hotel_id:'A',...stay})
assert.equal(hotelPlanQuery({hotel_id:['A','B'],...stay,adults:'3'}),null)
assert.equal(hotelStayError({...stay,check_in:'2028-02-30'},'2028-01-01'),'请选择有效的入住和离店日期')
const booking=new URL(officialHotelSearch({name:'酒店 & 公寓'},stay))
assert.equal(booking.origin,'https://hotel.bestwehotel.com')
assert.equal(booking.searchParams.get('queryWords'),'酒店 & 公寓')
assert.equal(booking.searchParams.get('checkinDate'),stay.check_in)
assert.equal(booking.searchParams.get('checkoutDate'),stay.check_out)
assert.equal(booking.searchParams.get('extend'),'1,3,0,0,0,0')
const anchor={longitude:121.4,latitude:31.2,precision:'mapped_poi_point'}
const nearby=hotelsByVenue([
 {...hotels[0],longitude:121.42,latitude:31.2,precision:'mapped_poi_point'},
 {...hotels[1],longitude:121.401,latitude:31.2,precision:'road_centroid'},
 {...hotels[2],longitude:0,latitude:0},
],anchor)
assert.deepEqual(nearby.map(row=>row.id),['B','A','C'])
assert(nearby[0].approximate&&nearby[0].distanceKm<1)
assert.equal(nearby[1].approximate,false)
assert.equal(nearby[2].distanceKm,null)
assert.equal(hotelMapPoint({longitude:null,latitude:null}),null)

const calls=[]
const all=await fetchResourceOptions('/hotels',async path=>{
 const params=new URL(path,'http://localhost').searchParams,page=Number(params.get('page'))
 calls.push(page)
 assert.equal(params.get('page_size'),'100')
 return {list:Array.from({length:page===3?5:100},(_,i)=>({id:100*(page-1)+i})),total:205}
})
assert.deepEqual(calls,[1,2,3]);assert.equal(all.length,205);assert.equal(all.at(-1).id,204)
await assert.rejects(fetchResourceOptions('/venues',async path=>{
 if(path.includes('page=2'))throw Error('second page unavailable')
 return {list:[venues[0]],total:126}
}),/second page unavailable/)
console.log('Resource options: bilingual name matching, district intersections, selection invalidation, duplicate names and full pagination passed.')
