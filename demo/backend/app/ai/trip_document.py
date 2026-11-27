"""Deterministic unified trip document. Child snapshots remain authoritative."""
from copy import deepcopy
import json

def unique(items):
 result=[]
 for item in items:
  if item not in result:result.append(deepcopy(item))
 return result

def build_trip_document(content):
 days=content['days'];root=content['requirements'];evidence=[];fingerprints={};source_map={}
 for day in days:
  date=day['activity_date'];mapping={};source_map[date]=mapping
  for raw in day['proposal']['evidence']:
   # IDs and retrieval timestamps are contextual; semantic ownership and route
   # provenance are part of identity, so shared URLs cannot collapse route legs.
   identity={k:v for k,v in raw.items() if k not in ('id','retrieved_at','published_at')}
   key=json.dumps(identity,sort_keys=True,ensure_ascii=False,separators=(',',':'))
   if key not in fingerprints:
    item=deepcopy(raw);item['id']=f'S{len(evidence)+1:03d}';item['used_dates']=[];item['retrievals']=[]
    fingerprints[key]=item;evidence.append(item)
   item=fingerprints[key];mapping[raw['id']]=item['id']
   if date not in item['used_dates']:item['used_dates'].append(date)
   retrieval={k:raw.get(k) for k in ('retrieved_at','published_at')};retrieval['activity_date']=date
   if retrieval not in item['retrievals']:item['retrievals'].append(retrieval)
 def remap(ids,date):return unique([source_map[date][id] for id in ids])
 timeline=[];cards={};themes=[];conditions=[];interests=[];costdays=[];checks=[];alternatives=[];mandatory_subtotals=[]
 for day in days:
  date=day['activity_date'];p=day['proposal'];sections=p['sections'];summary=sections['summary']
  themes.append(dict(activity_date=date,theme=summary['theme'],fit_reason=summary['fit_reason']))
  conditions+=summary.get('conditions',[])
  interest=p['requirements'].get('interests',[]);interests+=interest if isinstance(interest,list) else [interest]
  rows=deepcopy(sections['timeline'])
  for row in rows:row['basis_ids']=remap(row.get('basis_ids',[]),date)
  timeline.append(dict(activity_date=date,theme=summary['theme'],requirements=deepcopy(p['requirements']),time_check=deepcopy(sections['time_check']),rows=rows,weather=deepcopy(p.get('weather')),routing=deepcopy(p.get('routing')),hotel=deepcopy(p['hotel']),venues=deepcopy(p['venues'])))
  claims={c['id']:c for c in p['claims']}
  for card in sections['stop_cards']:
   sources=unique([id for claimid in card['claim_ids'] for id in claims[claimid]['evidence_ids']])
   if card['venue_id'] not in cards:
    cards[card['venue_id']]=dict(venue_id=card['venue_id'],name=card['name'],address=card['address'],cultural_intro=card['cultural_intro'],visitor_information=deepcopy(card.get('visitor_information')),evidence_ids=remap(sources,date),dates=[],occurrences=[])
    if card.get('guide_introduction'):
     intro=deepcopy(card['guide_introduction']);intro['citation_map']={original:source_map[date][id] for original,id in intro['citation_map'].items()};intro['evidence_ids']=remap(intro['evidence_ids'],date);cards[card['venue_id']]['guide_introduction']=intro
   target=cards[card['venue_id']];target['dates'].append(date)
   activities=deepcopy(card['activities'])
   for activity in activities:activity['evidence_ids']=remap(activity['evidence_ids'],date)
   target['occurrences'].append(dict(activity_date=date,recommendation_reason=card['recommendation_reason'],activities=activities,learning_takeaway=card['learning_takeaway'],evidence_ids=remap(sources,date)))
  mandatory=[]
  for raw in sections['costs']['items']:
   if raw.get('mandatory') is not True or raw.get('item_type')=='hotel':continue
   if raw.get('status')!='quoted' or not isinstance(raw.get('amount'),(int,float)) or isinstance(raw.get('amount'),bool) or raw['amount']<=0 or not raw.get('unit') or not raw.get('currency') or not raw.get('evidence_ids'):continue
   item=deepcopy(raw);item['evidence_ids']=remap(item.get('evidence_ids',[]),date);mandatory.append(item)
   if item.get('subtotal_cny') is not None:mandatory_subtotals.append(item['subtotal_cny'])
  costdays.append(dict(activity_date=date,participants=p['requirements']['adults'],routing=deepcopy(p.get('routing')),mandatory_items=mandatory))
  checks+=sections['departure'].get('checks',[]);alternatives+=sections['departure'].get('alternatives',[])
 return dict(schema_version='trip-document-v1',summary=dict(day_count=len(days),venue_count=len(cards),interests=unique(interests),themes=themes,conditions=unique(conditions)),trip_conditions=dict(hotel=deepcopy(content['hotel']),check_in=root['check_in'],check_out=root['check_out'],adults=root['adults']),timeline=timeline,stop_cards=list(cards.values()),costs=dict(hotel_price=deepcopy(content.get('hotel_price')),daily=costdays,known_mandatory_subtotal_cny=round(sum(mandatory_subtotals),2) if mandatory_subtotals else None,total_cny=None),departure=dict(checks=unique(checks),alternatives=unique(alternatives)),evidence=evidence,source_map=source_map)
