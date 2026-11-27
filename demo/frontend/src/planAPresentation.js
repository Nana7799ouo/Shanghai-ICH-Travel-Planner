import {isLocalVisitorEvidence} from './visitorInformation.js'
import {locale,t} from './i18n.js'
import {resourceText} from './resourceI18n.js'
export function isPlanA(value){return value?.schema_version==='plan-v1'&&value?.sop_id==='A'}
export function known(value,unit=''){return value===null||value===undefined||value===''?t('待核实'):`${value}${unit?t(unit):''}`}
export function planTime(offset,start){
 if(offset==null||!Number.isFinite(Number(offset)))return ''
 if(!/^\d{2}:\d{2}$/.test(start||''))return ''
 const [h,m]=start.split(':').map(Number),total=h*60+m+Number(offset),days=Math.floor(total/1440),clock=`${String(Math.floor(total%1440/60)).padStart(2,'0')}:${String(total%60).padStart(2,'0')}`
 return (days?(locale.value==='en'?`${t('次日')}${days>1?`(+${days} ${t('天')}) `:' '}`:`次日${days>1?'（+'+days+'天）':''} `):'')+clock
}
export const travelLabels={walk:'步行',public_transit:'公共交通',taxi:'出租车',driving:'自驾',unknown:'待确认'}
export const endLabels={hotel:'返回酒店',last_venue:'最后一站结束',unknown:'待确认'}
export const durationLabels={official_fixed:'官方固定时长',suggested:'可调整建议',route_queried:'已查询路线参考',estimated:'估算',unknown:'待核实'}
export function durationText(row){const range=row.duration_range_minutes;if(range?.min!=null&&range?.max!=null)return `${range.min}${locale.value==='en'?'–':'—'}${range.max}${t(' 分钟')}`;return known(row.duration_minutes,' 分钟')}
export function itemText(value){return typeof value==='string'?value:value?.description||value?.label||value?.message||value?.text||'待确认'}
export function diningStops(rows){return (rows||[]).filter(row=>row.type==='dining'&&row.dining).map(row=>row.dining)}
const diningUnits={set:['套','set'],bag:['袋','bag'],person:['人','person']}
export function diningPriceText(price){
 const unit=diningUnits[price.unit]?.[locale.value==='en'?1:0]
 return `${price.kind==='estimate'?t('约')+' ':''}¥${price.amount_cny}${unit?' / '+unit:''}`
}
export function diningPriceStatus(price,activityDate){
 if(price.kind==='estimate')return t('公开参考价')
 return t(activityDate&&price.valid_through&&price.valid_through<activityDate?'往期渠道价':'渠道公示价')
}

export function planActivityDate(row){const plan=row.proposal||row.content||row;if(plan.schema_version==='trip-v1'){const dates=(plan.days||[]).map(day=>day.activity_date).filter(Boolean).sort();return dates.length?dates[0]+(dates.length>1?' – '+dates.at(-1):''):known(null)}return isPlanA(plan)?known(plan.sections?.trip_conditions?.date):row.requirements?.check_in||row.created_at||'未提供'}

export function timelineStage(row,index,rows=[]){
 const visits=rows.slice(0,index+1).filter(r=>r.type==='visit').length
 if(row.type==='visit')return locale.value==='en'?`Stop ${visits}`:`第${visits}站`
 if(row.type==='activity')return t('场馆活动')
 if(row.type==='dining')return t('餐饮与美食')
 if(row.type==='return')return t('返程')
 if(row.type==='buffer'||row.type==='break')return t('休息机动')
 if(row.type==='travel')return rows.slice(0,index).some(r=>r.type==='visit')?t('转场'):t('出发')
 return locale.value==='en'?`Step ${index+1}`:`第${index+1}步`
}
export function timelineMoment(row,index,rows,start){
 const begin=planTime(row.start_offset_minutes,start)
 if(!begin)return timelineStage(row,index,rows)
 if(['visit','activity','dining','break'].includes(row.type)&&Number.isFinite(row.duration_minutes)&&row.duration_minutes>0){
  return `${begin}–${planTime(Number(row.start_offset_minutes)+row.duration_minutes,start)}`
 }
 return begin
}
export function mandatoryCosts(items=[],evidence=[]){return items.filter(item=>item.mandatory===true&&['venue','transport','other'].includes(item.item_type)&&typeof item.amount==='number'&&Number.isFinite(item.amount)&&item.amount>0&&item.currency&&item.unit&&item.status==='quoted'&&(item.evidence_ids||[]).some(id=>evidence.some(e=>e.id===id&&['local','web'].includes(e.source_type)&&typeof e.text==='string'&&e.text.trim()&&(/^https?:\/\//.test(e.url||'')||isLocalVisitorEvidence(e)))))}
export function conciseDeparture(items=[]){
 const rest=[],seen=new Set();let venue=false,route=false,hotel=false
 for(const item of items){const text=itemText(item);if(!text||seen.has(text))continue;seen.add(text)
  // Preserve date-specific closures and schedule exceptions rather than hiding them in a generic reminder.
  if(/schedule|opening windows?|activity slot|closed on|closed during|休馆|闭馆日|不开放|开放时段|参观时段|午休|日期.*核|活动日期|出发时刻|开始时间|Complete your trip|Provide.*(?:date|time)|补充行程|计划.*调整/i.test(text)){rest.push(text);continue}
  if(/房型|房间|库存|结算|税费|room|hotel|taxes/i.test(text)){hotel=true;continue}
  if(/交通|路线|车程|导航|换乘|route|transport|travel duration|navigation|transfers/i.test(text)){route=true;continue}
  if(/开放|营业|接待|预约|活动|服务|收费|费用|opening|reservation|venue|admission|activities|class|charges|booking/i.test(text)){venue=true;continue}
  rest.push(text)
 }
 const en=locale.value==='en'
 return [...(venue?[en?'Before departure, confirm venue opening, reservations and required charges; contact each venue yourself about unclear details.':'出发前核对各馆开放、预约与必付费用；不明事项请亲自联系场馆核查。']:[]),...(route?[en?'Refresh navigation and check service hours, transfers and walking connections.':'临行刷新导航，核对运营时段、换乘及步行衔接。']:[]),...(hotel?[en?'Confirm room allocation, availability and the final hotel charge.':'确认酒店房型组合、库存与最终结算价。']:[]),...rest]
}
export function conciseAlternatives(items=[]){
 const en=locale.value==='en',other=[];let standard=false
 for(const item of items){const text=itemText(item);if(/read the cited|prepare questions|阅读已登记|整理问题|shorten the route|缩短线路/i.test(text)){standard=true;continue}if(!other.includes(text))other.push(text)}
 return [...(standard?[en?'If a venue is closed or weather disrupts travel, shorten the route or reschedule. Confirm another venue’s opening and availability before substituting it; classes and performances are not guaranteed.':'遇闭馆或天气影响，可缩短线路或改期；更换场馆前先确认其开放与接待，不临时承诺课程或演出。']:[]),...other]
}

function localizeTimelineLabel(label,venueName=''){
 if(typeof label!=='string')return label
 if(/资料阅读与思考|source reading and reflection|参观展馆，品味非遗文化|Explore the venue and its heritage/.test(label)){const prefix=label.split(/资料阅读与思考|source reading and reflection|参观展馆，品味非遗文化|Explore the venue and its heritage/)[0].replace(/[·\s]+$/,'');return `${venueName||resourceText(prefix)} · ${locale.value==='en'?'Explore the venue and its heritage (suggested)':'参观展馆，品味非遗文化（建议）'}`}
 if(locale.value!=='en')return label
 const reading='资料阅读与思考（可调整建议）'
 if(label.endsWith(reading)){const prefix=label.slice(0,-reading.length);return `${venueName||resourceText(prefix)} · ${t(reading)}`}
 if(label==='可调整缓冲')return t(label)
 const adjustable='（可调整建议）'
 if(label.endsWith(adjustable))return `${label.slice(0,-adjustable.length)}${t(adjustable)}`
 return label
}
export function timelineLabel(row,plan={}){
 const venues=plan.sections?.stop_cards||plan.venues||[]
 const place=id=>id===plan.hotel?.id?plan.hotel?.name:venues.find(v=>(v.venue_id||v.id)===id)?.name
 const visit=venues.find(v=>(v.venue_id||v.id)===(row.to_id||row.venue_id))
 if(row.type==='return')return `${t('返回')}${plan.hotel?.name||t('酒店')}`
 if(row.type==='travel')return row.to_id===plan.hotel?.id?`${t('返回')}${plan.hotel?.name||t('酒店')}`:`${t('前往')}${place(row.to_id)||t('下一站')}`
 if(row.type==='activity')return `${row.label} · ${t('待预约')}`
 if(row.type==='dining')return row.dining?.name||row.label
 if(row.type==='break'&&['午餐与休整','Lunch and rest'].includes(row.label))return t('午餐与休整')
 return localizeTimelineLabel(row.label,visit?.name)||({visit:t('场馆停留'),break:t('休息'),buffer:t('机动时间')}[row.type])||t('行程安排')
}
