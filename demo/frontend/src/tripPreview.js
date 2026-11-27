// Read-only consolidated preview. Incomplete dates never become a saved plan.
export function partialTripPreview(session){
 if(session?.kind!=='multi_day'||session.proposal)return null
 const complete=(session.days||[]).filter(day=>day.state?.proposal&&['awaiting_confirmation','submitted'].includes(day.state.status))
 if(!complete.length)return null
 const first=complete[0].state.proposal
 return {schema_version:'trip-v1',sop_id:'A',language:session.language,title:session.language==='en'?'Multi-day heritage trip draft':'多日非遗旅行策划草案',partial:true,missing_dates:(session.days||[]).filter(day=>!complete.includes(day)).map(day=>day.activity_date),requirements:session.requirements,hotel:first.hotel,hotel_price:first.hotel_price,days:complete.map(day=>({activity_date:day.activity_date,proposal:day.state.proposal}))}
}
