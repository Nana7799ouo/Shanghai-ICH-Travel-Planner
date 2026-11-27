import {date} from './api.js'
import hotelClasses from './assets/wehotel_hotel_classes.json' with {type:'json'}

export const HOTEL_CLASS_LABELS = hotelClasses.labels

export function hotelClass(hotel){
  return Object.hasOwn(hotelClasses.by_hotel_id,hotel?.id) ? hotelClasses.by_hotel_id[hotel.id] : ''
}

export function hotelStayError({check_in,check_out,adults},today=date(new Date())) {
  const calendarDate=value=>typeof value==='string'&&/^\d{4}-\d{2}-\d{2}$/.test(value)&&
    Number.isFinite(Date.parse(value))&&new Date(value).toISOString().slice(0,10)===value
  if(!calendarDate(check_in)||!calendarDate(check_out)||check_in<today||check_out<=check_in)
    return '请选择有效的入住和离店日期'
  if((Date.parse(check_out)-Date.parse(check_in))/86400000>30)return '住宿不能超过30晚'
  if(!Number.isInteger(adults)||adults<1||adults>8)return '成人人数须为1至8人'
  return ''
}

export function hotelPlanQuery(query) {
  const {hotel_id,check_in,check_out}=query
  if(typeof hotel_id!=='string'||!hotel_id.trim()||hotel_id.length>80||
    typeof query.adults!=='string'||!/^\d$/.test(query.adults))return null
  const stay={check_in,check_out,adults:Number(query.adults)}
  return hotelStayError(stay)?null:{hotel_id,...stay}
}

export function officialHotelSearch(hotel,{check_in,check_out,adults}) {
  const url=new URL('https://hotel.bestwehotel.com/HotelSearch/')
  url.search=new URLSearchParams({checkinDate:check_in,checkoutDate:check_out,cityCode:'AR04567',
    cityName:'上海',queryWords:hotel.name,extend:`1,${adults},0,0,0,0`}).toString()
  return url.href
}

export function hotelMapPoint(record) {
  const {longitude:lon,latitude:lat}=record||{}
  return Number.isFinite(lon)&&Number.isFinite(lat)&&Math.abs(lon)<=180&&Math.abs(lat)<=90&&(lon!==0||lat!==0)?[lon,lat]:null
}

export function hotelsByVenue(hotels,venue) {
  const point=hotelMapPoint(venue)
  if(!point)return hotels
  const [lon,lat]=point.map(degrees=>degrees*Math.PI/180)
  const precise=record=>['mapped_poi_point','mapped_object_centroid'].includes(record.precision)
  return hotels.map(hotel=>{
    const coords=hotelMapPoint(hotel)
    if(!coords)return {...hotel,distanceKm:null,approximate:true}
    const [x,y]=coords.map(degrees=>degrees*Math.PI/180)
    const haversine=Math.sin((y-lat)/2)**2+Math.cos(lat)*Math.cos(y)*Math.sin((x-lon)/2)**2
    return {...hotel,distanceKm:2*6371.0088*Math.asin(Math.sqrt(Math.min(1,haversine))),
      approximate:!precise(hotel)||!precise(venue)}
  }).sort((a,b)=>(a.distanceKm??Infinity)-(b.distanceKm??Infinity)||a.id.localeCompare(b.id))
}
