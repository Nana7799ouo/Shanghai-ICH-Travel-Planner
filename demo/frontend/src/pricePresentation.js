import {safeUrl} from './api.js'
import {locale,t} from './i18n.js'
function clean(value){return typeof value==='string'?value.replace(/<br\s*\/?\s*>/gi,'；').replace(/<[^>]*>/g,'').trim():''}
export function priceConditions(value){
 if(typeof value==='string')return clean(value)
 if(!value||typeof value!=='object')return t('具体入住条件请官网确认')
 const lines=[]
 if(Number.isFinite(Number(value.nights))&&Number(value.nights)>0)lines.push(`${t('入住 ')}${Number(value.nights)}${t(' 晚')}`)
 if(Number.isFinite(Number(value.maximum_guests))&&Number(value.maximum_guests)>0)lines.push(`${t('房型最多入住 ')}${Number(value.maximum_guests)}${t(' 人')}`)
 if(value.breakfast_count!==null&&value.breakfast_count!==undefined&&value.breakfast_count!==''&&Number.isFinite(Number(value.breakfast_count)))lines.push(`${t('早餐数量：')}${Number(value.breakfast_count)}${t('（适用对象请官网确认）')}`)
 if(clean(value.cancellation))lines.push(`${t('取消规则：')}${clean(value.cancellation)}`)
 if(clean(value.occupancy_note))lines.push(clean(value.occupancy_note))
 const payment=clean(value.payment_note||value.payment_description)
 if(payment)lines.push(`${t('付款要求：')}${payment}`)
 else if(value.payment_required!==undefined)lines.push(t('付款要求需官网确认'))
 return lines.join('\n')||t('具体入住条件请官网确认')
}
export function priceScope(conditions){return `${t('每间房展示价；')}${Number(conditions?.nights)>1?t('多晚均价或总价口径尚未核实；'):''}${t('税费和最终总价以官网为准')}`}
export function checkedTime(value){if(!value)return t('未返回');const date=new Date(value);return Number.isNaN(date.valueOf())?t('查询时间格式不可用'):new Intl.DateTimeFormat(locale.value==='en'?'en-GB':'zh-CN',{timeZone:'Asia/Shanghai',year:'numeric',month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit',second:'2-digit',hour12:false}).format(date)+t('（北京时间）')}
export function priceSources(result){const seen=new Set();return [...(result?.sources||[]),...(result?.rooms||[]).map(r=>({title:t('官方酒店房型查询页面'),url:r.source_url}))].filter(s=>{const url=safeUrl(s.url||s.source_url);if(!url)return false;const u=new URL(url);if(/\/api(?:\/|$)/i.test(u.pathname)||seen.has(url))return false;seen.add(url);return true}).map(s=>({...s,title:t('官方酒店房型查询页面')}))}

export function roomOptions(result={}){
 const rows=Array.isArray(result.room_options)?result.room_options:(result.rooms||[]).map((room,index)=>({...room,quote_id:`legacy-${index}`,capacity:room.conditions?.maximum_guests??null,quote_unit:room.quote_unit||'display_unit_unknown'}))
 return rows.filter(room=>typeof room.price==='number'&&Number.isFinite(room.price)&&room.price>=0&&room.currency&&safeUrl(room.source_url))
}
export function roomCombinations(result={}){return (result.combinations||[]).filter(option=>Array.isArray(option.allocations)&&option.allocations.length&&typeof option.display_price_sum==='number'&&Number.isFinite(option.display_price_sum)&&option.allocations.every(room=>typeof room.adults==='number'&&room.adults>0&&typeof room.capacity==='number'&&room.capacity>=room.adults&&safeUrl(room.source_url)))}
export function combinationTotal(option){return option.quote_unit==='room_night'&&option.pricing_basis==='reference_quoted_unit_sum'&&typeof option.stay_total==='number'&&Number.isFinite(option.stay_total)?`${t('入住参考总价：')}${option.stay_total} ${option.currency}`:t('入住参考总价暂不能计算；多晚报价口径未明确时不按晚数相乘。')}
