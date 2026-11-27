import {publicEvidence} from './visitorInformation.js'
import {mandatoryCosts} from './planAPresentation.js'
import {remapPlanGuide} from './planGuideIntroduction.js'
const list=value=>Array.isArray(value)?value:value?[value]:[]
const unique=values=>[...new Map(values.map(value=>[JSON.stringify(value),value])).values()]
const stable=value=>Array.isArray(value)?value.map(stable):value&&typeof value==='object'?Object.fromEntries(Object.keys(value).sort().map(key=>[key,stable(value[key])])):value
export function tripDocument(value){return value.document?.schema_version==='trip-document-v1'?value.document:buildTripDocument(value)}
export function buildTripDocument(value){
 value=JSON.parse(JSON.stringify(value))
 const days=value.days||[],evidence=[],fingerprints=new Map(),source_map={},timeline=[],stops=new Map(),daily=[],checks=[],alternatives=[],themes=[],conditions=[],interests=[]
 for(const day of days){const date=day.activity_date,p=day.proposal||{},s=p.sections||{},map={};source_map[date]=map
  for(const item of p.evidence||[]){
   const identity=Object.fromEntries(Object.entries(item).filter(([key])=>!['id','retrieved_at','published_at'].includes(key))),fingerprint=JSON.stringify(stable(identity))
   let merged=fingerprints.get(fingerprint)
   if(!merged){merged={...item,id:`S${String(evidence.length+1).padStart(3,'0')}`,used_dates:[],retrievals:[]};fingerprints.set(fingerprint,merged);evidence.push(merged)}
   map[item.id]=merged.id;if(!merged.used_dates.includes(date))merged.used_dates.push(date)
   const retrieval={activity_date:date,retrieved_at:item.retrieved_at??null,published_at:item.published_at??null}
   if(!merged.retrievals.some(value=>JSON.stringify(value)===JSON.stringify(retrieval)))merged.retrievals.push(retrieval)
  }
  const refs=ids=>unique(list(ids).map(id=>map[id]).filter(Boolean))
  const claimRefs=ids=>refs(list(ids).flatMap(id=>(p.claims||[]).find(claim=>claim.id===id)?.evidence_ids||[]))
  const remapActivity=item=>typeof item==='object'?{...item,evidence_ids:refs(item.evidence_ids)}:item
  const req={...(value.requirements?.days||[]).find(item=>item.activity_date===date),...(p.requirements||{}),...(s.trip_conditions||{}),activity_date:date}
  themes.push({activity_date:date,theme:s.summary?.theme,fit_reason:s.summary?.fit_reason});conditions.push(...list(s.summary?.conditions));interests.push(...list(req.interests))
  timeline.push({activity_date:date,theme:s.summary?.theme,requirements:req,time_check:s.time_check||{},rows:(s.timeline||[]).map(row=>({...row,basis_ids:refs(row.basis_ids)})),weather:p.weather,routing:p.routing,hotel:p.hotel||value.hotel,venues:s.stop_cards||[]})
  for(const stop of s.stop_cards||[]){const key=stop.venue_id||stop.id||stop.name;let merged=stops.get(key);const ids=claimRefs(stop.claim_ids).length?claimRefs(stop.claim_ids):refs(stop.evidence_ids);if(!merged){merged={...stop,venue_id:key,evidence_ids:ids,dates:[],occurrences:[]};if(stop.guide_introduction)merged.guide_introduction=remapPlanGuide(stop.guide_introduction,map);stops.set(key,merged)}merged.dates.push(date);merged.occurrences.push({activity_date:date,recommendation_reason:stop.recommendation_reason,activities:list(stop.activities).map(remapActivity),learning_takeaway:stop.learning_takeaway,evidence_ids:ids})}
  daily.push({activity_date:date,participants:req.participants??value.requirements?.adults,routing:p.routing,mandatory_items:mandatoryCosts(s.costs?.items||[],p.evidence||[]).map(item=>({...item,evidence_ids:refs(item.evidence_ids)}))})
  checks.push(...list(s.departure?.checks));alternatives.push(...list(s.departure?.alternatives))
 }
 return {schema_version:'trip-document-v1',summary:{day_count:days.length,venue_count:stops.size,interests:unique(interests),themes,conditions:unique(conditions)},trip_conditions:{hotel:value.hotel,check_in:value.requirements?.check_in,check_out:value.requirements?.check_out,adults:value.requirements?.adults},timeline,stop_cards:[...stops.values()],costs:{hotel_price:value.hotel_price,daily,total_cny:null},departure:{checks:unique(checks),alternatives:unique(alternatives)},evidence,source_map}
}
export function globalReferences(ids,document){return [...new Set(list(ids))].map(id=>({id,index:publicEvidence(document.evidence).findIndex(item=>item.id===id)+1})).filter(item=>item.index>0)}
