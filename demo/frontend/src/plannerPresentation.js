import {t} from './i18n.js'
export function interestText(value){return Array.isArray(value)?value.map(String).join('、'):typeof value==='string'?value:''}
export function plannerResultReply(state){
 const code=state?.result_code||state?.retrieval_diagnostics?.reason
 const messages={no_interest_match:'根据当前已收录资料，{radius}公里范围内没有符合您文化兴趣的场馆。可改选下方类别，或更换酒店、调整范围。',no_venues_in_radius:'当前{radius}公里范围内没有已收录的非遗场馆。请更换酒店或调整范围。',evidence_not_obtained:'范围内有场馆，但目前没有取得与您的兴趣相符的充分介绍资料。可以尝试其他类别，或调整酒店与范围。'}
 return messages[code]?t(messages[code],{radius:state?.requirements?.radius_km??'—'}):state?.reply||''
}
export function plannerPayload(mode,message,requirements,interests){
 if(mode==='message')return {message:String(message||'').trim()}
 const normalized={...requirements,interests:String(interests||'').split(/[,，、\n]/).map(x=>x.trim()).filter(Boolean)}
 for(const field of ['activity_date','start_time','budget_cny'])if(field in normalized&&normalized[field]==='')normalized[field]=null
 if(normalized.budget_cny!=null)normalized.budget_cny=Number(normalized.budget_cny)
 if('travel_mode' in normalized&&!normalized.travel_mode)normalized.travel_mode='unknown'
 if('end_anchor' in normalized&&!normalized.end_anchor)normalized.end_anchor='unknown'
 return {message:'',requirements:normalized}
}
export function optionalPlanRequirements(){return {activity_date:null,start_time:null,travel_mode:'unknown',end_anchor:'unknown',budget_cny:null}}

export function plannerStatusLabel(state){
 const code=state?.result_code||state?.retrieval_diagnostics?.reason
 const reasons={guide_source_validation_failed:'场馆资料校验未通过',plan_validation_failed:'策划内容校验未通过',model_unavailable:'策划模型暂不可用',no_venues_in_radius:'当前范围无场馆',no_interest_match:'无匹配场馆',evidence_not_obtained:'场馆资料不足',retrieval_failed:'检索暂不可用'}
 if(reasons[code])return reasons[code]
 return ({editing:'每日配置待生成',partial:'部分日期需要重试',needs_information:'等待补充需求',awaiting_confirmation:'等待你确认',submitted:'已提交',insufficient_evidence:'资料不足',unavailable:'服务暂不可用'})[state?.status]||'处理中'
}
