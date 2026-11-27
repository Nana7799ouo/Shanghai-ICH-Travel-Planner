import {interestText} from './plannerPresentation.js'
import {combinedInterests,interestParts,restoreInterests} from './heritageInterests.js'
export function defaultDay(activity_date){return {activity_date,start_time:'09:00',return_time:'17:00',travel_mode:'unknown',end_anchor:'hotel',budget_cny:null,interest_category_ids:[],interest:'',radius_km:5,message:''}}
export function reconcileDays(dates,previous=[]){return [...new Set(dates||[])].sort().map(date=>previous.find(day=>day.activity_date===date)||defaultDay(date))}
export function isActivityDateInStay(value,{check_in,check_out}){
 return !!(value&&check_in&&check_out&&check_in<check_out&&check_in<=value&&value<=check_out)
}
export function changeStayDate(stay,field,value){
 const changed={...stay,[field]:value}
 if(field==='check_in'&&value&&(!stay.check_out||stay.check_out<=value)){
  const midnight=Date.parse(value),dayMs=86400000
  const previousNights=(Date.parse(stay.check_out)-Date.parse(stay.check_in))/dayMs
  const nights=previousNights>0?previousNights:1
  changed.check_out=new Date(midnight+nights*dayMs).toISOString().slice(0,10)
 }
 return changed
}
export function reconcileOtherActivityDates(dates,days){
 const themedDates=days.filter(day=>day.theme_id).map(day=>day.activity_date)
 return reconcileDays([...(dates||[]),...themedDates],days)
}
export function dayMinutes(day){const parse=value=>/^([01]\d|2[0-3]):[0-5]\d$/.test(value||'')?Number(value.slice(0,2))*60+Number(value.slice(3)):NaN;const minutes=parse(day.return_time)-parse(day.start_time);return minutes>0?minutes:null}
export function dailyRequirements(shared,days){return {...shared,days:days.map(day=>({activity_date:day.activity_date,start_time:day.start_time,return_time:day.return_time,travel_mode:day.travel_mode,end_anchor:day.end_anchor,budget_cny:day.budget_cny==null||day.budget_cny===''?null:Number(day.budget_cny),interests:combinedInterests(day),interest_category_ids:interestParts(day).ids,radius_km:Number(day.radius_km),...(day.theme_id?{theme_id:day.theme_id}:{})}))}}
export function validateDays(shared,days){if(!shared.hotel_id||!shared.check_in||!shared.check_out||shared.check_out<=shared.check_in)return {code:'请填写酒店及有效入住离店日期'};if(!Number.isInteger(shared.adults)||shared.adults<1||shared.adults>8)return {code:'成人人数须为1至8人'};if((Date.parse(shared.check_out)-Date.parse(shared.check_in))/86400000>30)return {code:'住宿不能超过30晚'};if(days.length>31)return {code:'活动日期不能超过31天'};if(!days.length)return {code:'请选择至少一个活动日期'};for(const day of days){if(day.activity_date<shared.check_in||day.activity_date>shared.check_out)return {date:day.activity_date,code:'活动日期须在入住与离店日期之间'};if(dayMinutes(day)==null||dayMinutes(day)<30)return {date:day.activity_date,code:'每天至少安排30分钟，结束时刻须晚于开始时刻，不支持跨午夜'};if(!Number.isFinite(Number(day.radius_km))||Number(day.radius_km)<0.1||Number(day.radius_km)>100)return {date:day.activity_date,code:'活动半径须为0.1至100公里'};if(day.budget_cny!==null&&day.budget_cny!==''&&(!Number.isFinite(Number(day.budget_cny))||Number(day.budget_cny)<0))return {date:day.activity_date,code:'预算须为非负数'}}return null}
export function restoreDays(requirements){if(requirements?.days)return requirements.days.map(day=>({...defaultDay(day.activity_date),...day,...restoreInterests(day)}));const date=requirements?.activity_date||requirements?.check_in;if(!date)return [];const day={...defaultDay(date),...requirements,activity_date:date,...restoreInterests(requirements)};day.start_time=day.start_time||'09:00';if(!requirements.return_time){const minutes=dayMinutes({...day,return_time:'23:59'})!=null&&Number(requirements.duration_minutes)>0?Number(requirements.duration_minutes):480;const [h,m]=day.start_time.split(':').map(Number);const end=h*60+m+minutes;day.return_time=end<1440?`${String(Math.floor(end/60)).padStart(2,'0')}:${String(end%60).padStart(2,'0')}`:'17:00'}return [day]}
export function revisionRequirements(shared,days,saved){
 const draft=dailyRequirements(shared,days)
 const previous=dailyRequirements({},restoreDays(saved)).days
 const originals=new Map(saved.days.map(day=>[day.activity_date,day]))
 const displayed=new Map(previous.map(day=>[day.activity_date,JSON.stringify(day)]))
 // Older plans may display the same interests with different category IDs or labels.
 draft.days=draft.days.map(day=>displayed.get(day.activity_date)===JSON.stringify(day)?originals.get(day.activity_date):day)
 return draft
}
export function daySucceeded(day){return !!day?.state?.proposal&&['awaiting_confirmation','submitted'].includes(day.state.status)}
export function pendingDates(trip,days,forceDate){return days.filter(day=>forceDate?day.activity_date===forceDate:day.message?.trim()||!daySucceeded(trip?.days?.find(item=>item.activity_date===day.activity_date))).map(day=>day.activity_date)}
