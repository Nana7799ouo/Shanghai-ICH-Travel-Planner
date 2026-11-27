import {safeUrl} from './api.js'
import {hotelStayError,officialHotelSearch} from './hotelSearch.js'
import {locale,t} from './i18n.js'
import {diningPriceStatus,diningPriceText,diningStops} from './planAPresentation.js'
import {themeStops} from './themeExperiences.js'
import {publicEvidence} from './visitorInformation.js'
import {weatherFetchedAt} from './weatherPresentation.js'

const themeVenues=new Map(Object.values(themeStops).flat().filter(stop=>stop.venueId).map(stop=>[stop.venueId,stop]))
const pick=values=>values?.[locale.value==='en'?1:0]
const line=(label,value)=>value?`${t(label)} · ${value}`:''
const phoneLink=(number,label='电话咨询')=>/^[+\d][\d -]{6,19}$/.test(number||'')
  ? {label:`${t(label)} ${number}`,href:'tel:'+number.replace(/[ -]/g,'')}
  : null
function webLink(url,label){
 const href=/^https?:\/\//i.test(url||'')?safeUrl(url):''
 return href?{label,href}:null
}

function diningEntry(stop,day){
 const bakery=stop.kind==='bakery'
 const priceFacts=(stop.prices||[]).map(price=>{
  const deadline=price.valid_through? ` · ${t('使用截止')} ${price.valid_through}`:''
  return `${diningPriceStatus(price,day)} · ${price.label} ${diningPriceText(price)}${deadline}`
 })
 return {
  id:stop.id,kind:t(bakery?'糕点门店':'餐厅'),name:stop.name,
  verified:[line('地址',stop.address),...priceFacts],
  pending:[stop.booking_note||t(bakery?'联系门店核对当日供应和价格。':'联系餐厅核对当日餐位、菜单和价格。')],
  links:[phoneLink(stop.phone,bakery?'电话咨询':'电话订座'),webLink(stop.source_url,t('查看餐饮信息'))],
 }
}

function venueEntry(stop,rows,evidence){
 const info=stop.visitor_information
 const known=themeVenues.get(stop.venue_id)
 const curated=info?.projects&&(!known?.bookingRules||info.booking_rules)?info:null
 const fieldText=field=>field?.['summary_'+locale.value]||field?.summary
 const verified=[line('地址',stop.address)]
 const pending=[info?.['schedule_note_'+locale.value]||info?.schedule_note]
 if(curated||(info&&!known)){
  if(info.opening?.status==='published'&&!info.opening.needs_contact)verified.push(line('开放情况',fieldText(info.opening)))
  if(['paid','free'].includes(info.admission?.status)&&!info.admission.needs_contact)verified.push(line('参观收费',fieldText(info.admission)))
  for(const key of ['opening','admission','activities'])if(info[key]?.needs_contact)pending.push(fieldText(info[key]))
 }else if(known){
  verified.push(line('开放情况',pick(known.hours)))
  verified.push(pick(known.admission))
 }
 if(curated||known)verified.push(curated?info.admission['details_'+locale.value]:pick(known.priceNote))
 if(!curated)pending.push(pick(known?.bookingNote)||t('核对到访当天的开放、门票和活动预约。'))
 const activities=rows.filter(row=>row.type==='activity'&&row.to_id===stop.venue_id)
 const sourceIds=new Set(activities.flatMap(row=>row.basis_ids||[]))
 const activityLinks=evidence.filter(item=>item.venue_id===stop.venue_id&&item.scope==='current_service'&&sourceIds.has(item.id))
  .map(item=>webLink(item.url,t('活动预约说明')))
 return {
  id:stop.venue_id,kind:t('场馆'),name:stop.name,
  verified,pending:[...pending,...activities.map(row=>row.booking_note)],
  projects:curated?.projects||known?.projects,
  bookingRules:curated?.booking_rules||known?.bookingRules,
  wechat:curated?.wechat||known?.wechat,
  links:[...(curated?.booking_links||known?.links||[]).filter(link=>link.bookingInfo).map(link=>webLink(link.url,pick(link.label))),
         ...(curated?.phones||known?.phones||[]).map(phone=>phoneLink(phone.number,pick(phone.label))),...activityLinks],
 }
}

function hotelEntry(hotel,stay,price,status){
 const verified=[stay.check_in&&stay.check_out?`${stay.check_in} – ${stay.check_out}`:'']
 const pending=[t('核对最终库存、结算价和退改规则。')]
 if(status==='rates_found')verified.push(t('查到官网可订房型参考，库存以官网为准。'))
 else if(status==='no_inventory')verified.push(t('官网未返回可订房型，请核对入住日期或更换酒店。'))
 else pending.unshift(t('暂未核实房态，可以先到酒店官网确认。'))
 if(price.checked_at)verified.push(line('查询时间（北京时间）',weatherFetchedAt(price.checked_at)))
 const quotedPage=price.sources?.find(source=>/^https:\/\/hotel\.bestwehotel\.com\/HotelDetail(?:[/?#]|$)/i.test(source.url||''))?.url
 const entry=quotedPage||(hotel.name&&!hotelStayError(stay)?officialHotelSearch(hotel,stay):'')
 return {id:hotel.id,kind:t('酒店房态'),name:hotel.name,verified,pending,links:[webLink(entry,t('核对房态'))]}
}

export function bookingReviewEntries(proposal,review){
 const {sections={},hotel,requirements={},hotel_price={}}=proposal
 const rows=sections.timeline||[]
 const day=sections.trip_conditions?.date||requirements.activity_date
 const evidence=publicEvidence(proposal.evidence)
 return [
  ...diningStops(rows).map(stop=>diningEntry(stop,day)),
  ...(sections.stop_cards||[]).map(stop=>venueEntry(stop,rows,evidence)),
  ...(hotel?.name?[hotelEntry(hotel,requirements,hotel_price||{},review?.booking)]:[]),
 ].map(entry=>({
  ...entry,
  verified:entry.verified.filter(Boolean),
  pending:[...new Set(entry.pending.filter(Boolean))],
  links:[...new Map(entry.links.filter(Boolean).map(link=>[link.href,link])).values()],
 }))
}
