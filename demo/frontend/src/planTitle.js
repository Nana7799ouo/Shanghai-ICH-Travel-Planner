import {locale} from './i18n.js'
export function planTitle(plan={}){
 const r=plan.requirements||plan.trip_conditions||{},en=locale.value==='en'
 const cross=r.check_in?.slice(0,4)!==r.check_out?.slice(0,4)
 const date=value=>/^\d{4}-\d{2}-\d{2}$/.test(value||'')?`${cross?value.slice(0,4)+'.':''}${Number(value.slice(5,7))}.${Number(value.slice(8,10))}`:''
 const dates=[date(r.check_in),date(r.check_out)].filter(Boolean).join('-')
 const days=plan.days?.some(d=>d.proposal?.requirements?.interests)?plan.days.map(d=>d.proposal?.requirements):r.days||[]
 const asList=value=>Array.isArray(value)?value:value?[value]:[]
 const interests=[...asList(r.interests),...days.flatMap(d=>asList(d?.interests))].flatMap(v=>String(v).split(/[,，、;；/]+/)).map(v=>v.trim()).filter(Boolean)
 const topics=[...new Map(interests.map(v=>[v.toLowerCase(),v])).values()]
 const theme=topics.join(en?', ':'、')||plan.sections?.summary?.theme||plan.document?.summary?.themes?.map(d=>d.theme).filter(Boolean).join(en?', ':'、')
 if(!dates||!theme)return plan.title||(en?'Heritage travel plan':'非遗旅行策划书')
 return en?`${dates} ${theme} | Heritage travel plan`:`${dates}${theme}非遗旅行策划书`
}
