import {locale} from './i18n.js'
import {resourceRecordText} from './resourceI18n.js'
const words={heading:['逐段路线参考','Route estimates by leg'],costs:['交通参考估算','Transport cost estimates'],unknown:['暂无','Not available'],available:['路线已获取','Routes available'],partial:['部分路线未获取，完整交通时间与费用尚不确定。','Some routes are unavailable; complete travel time and cost remain unknown.'],unavailable:['路线服务暂不可用。','Route service temporarily unavailable.'],missing_key:['路线服务未配置。','Route service is not configured.'],invalid_key:['路线服务配置暂不可用。','Route service configuration is unavailable.'],quota_exceeded:['路线查询额度已用尽。','Route query quota exceeded.'],rate_limited:['路线查询暂时繁忙，请稍后重试。','Route service is busy. Try again shortly.'],no_route:['未找到可用路线。','No route was found.'],invalid_location:['位置不足，无法查询路线。','Location information is insufficient for routing.'],mode_required:['请指定出行方式后查询路线。','Choose a travel mode to obtain routes.'],walk:['步行','Walking'],walkCost:['步行未提供交通费用；不代表其他项目免费。','No transport fare is provided for walking; other items are not necessarily free.'],public_transit:['公共交通','Public transport'],taxi:['出租车','Taxi'],driving:['自驾','Driving'],lines:['换乘线路','Transit lines'],source:['来源','Source'],fetched:['查询时间（北京时间）','Retrieved (Beijing time)'],estimate:['路线与费用按查询时刻估算，受路况、入口及实际选择影响；出发前请重新核对，并非未来活动日期的交通预测。','Routes and fares reflect retrieval-time estimates and may vary with traffic, entrances and choices. Check again before travel; these are not forecasts for a future activity date.'],separate:['以下交通参考不计入已知必付费用或全包总额。','These transport estimates are excluded from known mandatory costs and any all-inclusive total.'],transit:['公交：每人单程','Transit: per person, one way'],taxiFare:['出租车：每车单程','Taxi: per vehicle, one way'],tolls:['自驾：仅过路费','Driving: tolls only'],taxiNote:['按每车估算；实际车型容量、车数和附加费待确认，不计算团体总价。','Estimates are per vehicle. Confirm vehicle capacity, vehicle count and extra charges; no group total is calculated.'],drivingNote:['不含油费与停车费，不是完整自驾费用。','Excludes fuel and parking; this is not a complete driving cost.'],subtotal:['已知各段公交小计','Subtotal for known transit legs'],missing:['缺失路段费用未计入。','Missing leg fares are excluded.'],people:['人数','People'],minute:['分钟','min'],totalTime:['已知行程用时（含已获取交通）','Known itinerary time (including retrieved travel)'],budget:['可用时间','Time budget'],incompleteTime:['仍有交通时间未知，完整用时待核实。','Some travel times remain unknown; verify the complete duration.'],legacyTime:['已知停留及机动安排；交通时间另行核实。','Known stop and buffer time; verify travel time separately.']}
export function routeLabel(key){return (words[key]||words.unknown)[locale.value==='en'?1:0]}
export function routeNumber(value,unit=''){return typeof value==='number'&&Number.isFinite(value)?`${Math.round(value*100)/100}${unit}`:routeLabel('unknown')}
export function legDistance(leg){return routeNumber(leg.distance_m==null?null:leg.distance_m/1000,' km')}
export function legDuration(leg){return (leg.duration_seconds==null?'':locale.value==='en'?'about ':'约')+routeNumber(leg.duration_seconds==null?null:Math.ceil(leg.duration_seconds/60),' '+routeLabel('minute'))}
export function routeName(id,plan){const records=[plan?.hotel,...(plan?.sections?.stop_cards||[]),...(plan?.venues||[])];const record=records.find(item=>item&&(item.id===id||item.venue_id===id||item.hotel_id===id));return record?resourceRecordText(record,'name'):String(id||routeLabel('unknown'))}
export function transitSubtotal(routing,adults){if(routing?.mode!=='public_transit'||!Number.isInteger(adults)||adults<1)return null;const fares=(routing.legs||[]).filter(leg=>leg.status==='available').map(leg=>leg.cost?.transit_fare_cny).filter(value=>typeof value==='number'&&Number.isFinite(value));return fares.length?fares.reduce((a,b)=>a+b,0)*adults:null}

export const routeText=(zh,en)=>locale.value==='en'?en:zh
export function routeDisplay(text,leg){return locale.value==='en'?(leg.names_en?.[text]||text):text}
export function stepLabel(step,index,leg){
 const steps=leg.steps||[],name=text=>routeDisplay(text,leg),before=steps.slice(0,index).filter(s=>['transit','railway'].includes(s.kind)),next=steps.slice(index+1).find(s=>['transit','railway'].includes(s.kind))
 if(step.kind==='walk'){
  const previous=before.at(-1)
  if(previous&&next)return `${routeText('步行换乘','Walk to transfer')}: ${name(previous.to_name)||routeText('下车站','arrival stop')} → ${name(next.from_name)||routeText('上车站','departure stop')}`
  if(next)return `${routeText('步行至','Walk to')} ${name(next.from_name)||routeText('上车站','departure stop')}`
  if(previous)return `${routeText('下车后步行至目的地','Walk from the arrival stop to your destination')} (${name(previous.to_name)})`
  return step.instruction?name(step.instruction):routeText('步行衔接','Walking connection')
 }
 if(step.kind==='transit'||step.kind==='railway')return `${before.length?routeText('换乘','Transfer to'):routeText('乘坐','Take')} ${name(step.name)||routeText('公共交通','public transport')}: ${name(step.from_name)||routeText('上车站未提供','departure stop not supplied')} → ${name(step.to_name)||routeText('下车站未提供','arrival stop not supplied')}`
 return step.instruction?name(step.instruction):routeText('乘车衔接','Vehicle connection')
}
export function stepMetrics(step){
 const distance=step.distance_m==null?routeText('距离未提供','distance not supplied'):(step.distance_m<1000?routeNumber(step.distance_m,' m'):routeNumber(step.distance_m/1000,' km'))
 const duration=step.duration_seconds==null?routeText('用时未提供','time not supplied'):legDuration(step)
 return [distance,duration,step.stop_count==null?'':`${step.stop_count} ${routeText('站',step.stop_count===1?'stop':'stops')}`].filter(Boolean).join(' · ')
}
