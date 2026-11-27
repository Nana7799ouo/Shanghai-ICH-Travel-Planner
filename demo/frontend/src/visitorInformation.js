import themeVenueVisits from '../../data/theme_venue_visits.json' with {type:'json'}

export const isPrivateEvidence=item=>item?.visibility==='internal'||item?.provenance?.visibility==='internal'
export const publicEvidence=items=>(items||[]).filter(item=>!isPrivateEvidence(item))
export const isLocalVisitorEvidence=item=>item?.scope==='venue_operations'&&item?.source_type==='local'&&item?.provenance?.visibility==='internal'&&String(item?.url||'').startsWith('local://venue-operations/')

export function stopVisitorInformation(venueId,stored){
 if(!Object.hasOwn(themeVenueVisits,venueId))return stored
 const profile=themeVenueVisits[venueId]
 const hasCurrentProjects=stored?.projects?.length&&(!profile.projects.some(item=>item.featured)||stored.projects.some(item=>item.featured))
 if(hasCurrentProjects&&stored.as_of_date>=profile.checkedOn&&(!profile.bookingRules||stored.booking_rules?.length))return stored
 const field=(summary,details)=>({
  summary_zh:summary[0],summary_en:summary[1],details_zh:details[0],details_en:details[1],
 })
 return {
  ...stored,
  as_of_date:profile.checkedOn,
  admission:field(profile.admission,profile.priceNote),
  opening:field(profile.hours,profile.hours),
  activities:field(profile.bookingNote,profile.bookingNote),
  booking_links:profile.links,
  booking_rules:profile.bookingRules,
  projects:profile.projects,
  wechat:profile.wechat,
 }
}

export function projectScheduleText(example,language){
 if(!example?.slots?.length)return ''
 const english=language==='en'
 const sessions=example.slots.map(([start,end,title])=>
  `${start}–${end}${title?` ${title[english?1:0]}`:''}`).join(english?', ':'、')
 return english
  ? `Published schedule for ${example.date} (reference only): ${sessions}. Check the official mini program for your visit date.`
  : `${example.date} 排期快照（仅供参考） · ${sessions}。实际场次及余量请查到访当日的馆方小程序。`
}
