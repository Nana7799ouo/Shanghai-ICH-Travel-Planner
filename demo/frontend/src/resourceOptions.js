import {ref,onMounted,onBeforeUnmount} from 'vue'
import {api,query} from './api.js'
import translations from './resourceRecords.v1.json' with {type:'json'}

const normalize=value=>String(value??'').normalize('NFKC').toLocaleLowerCase().replace(/\s+/gu,'')

export function matchesResource(record,search,{address=false}={}) {
  const words=String(search??'').trim().split(/\s+/u).map(normalize).filter(Boolean)
  if(!words.length)return true
  const known=translations[record.id]||{}
  const keys=address?['name','address']:['name']
  const texts=keys.flatMap(key=>[record[key],record[key+'_en'],record[key+'_zh'],known[key],known[key+'_en']]).filter(Boolean).map(normalize)
  return texts.some(text=>words.every(word=>text.includes(word)))
}

export function filterHotelOptions(hotels,district='',search='') {
  return hotels.filter(hotel=>(!district||hotel.district===district)&&matchesResource(hotel,search,{address:true}))
}

export function hotelDistrictOptions(hotels) {
  const counts=new Map()
  for(const hotel of hotels)if(hotel.district)counts.set(hotel.district,(counts.get(hotel.district)||0)+1)
  return [...counts].sort(([a],[b])=>a.localeCompare(b,'zh-CN')).map(([id,count])=>({id,count}))
}

export function hotelAfterDistrictChange(hotels,hotelId,district) {
  return !district||hotels.some(hotel=>hotel.id===hotelId&&hotel.district===district)?hotelId:''
}

export async function fetchResourceOptions(path,request=api) {
  const first=await request(path+query({page:1,page_size:100}))
  const rows=[...first.list]
  for(let page=2;page<=Math.ceil(first.total/100);page++) {
    rows.push(...(await request(path+query({page,page_size:100}))).list)
  }
  return rows
}

export function useResourceOptions(path) {
  const rows=ref([]),busy=ref(false),error=ref('')
  let alive=true,loaded=false,inFlight
  function load(force=false) {
    if(inFlight)return inFlight
    if(loaded&&!force)return Promise.resolve(rows.value)
    busy.value=true;error.value=''
    inFlight=fetchResourceOptions(path).then(data=>{
      if(alive){rows.value=data;loaded=true}
      return alive?data:[]
    }).catch(e=>{if(alive)error.value=e.message;return []}).finally(()=>{if(alive)busy.value=false;inFlight=undefined})
    return inFlight
  }
  onMounted(()=>load())
  onBeforeUnmount(()=>{alive=false})
  return {rows,busy,error,load}
}
