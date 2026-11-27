from .plan_presentation import plan_title
"""Versioned multi-day configuration and explicit single-record confirmation."""
from copy import deepcopy
from datetime import date,datetime,timezone
import json, math, re
from uuid import uuid4
from fastapi import HTTPException
from app.models import Hotel
from app.retirement import retired_ids
from app.venue_operations import public_information,theme_visit_profile
from .planner import PlanningSession,Plan,build_graph,compose_proposal,lookup_stay,lookup_weather,shanghai_today
from .plan_a import PlanEnvelopeV1
from .trip_discussion import accepts_review,hotel_booking,requested_option,review_plan
from .trip_document import build_trip_document
from .theme_routes import THEMES,with_theme_dining
SHARED={'hotel_id','check_in','check_out','adults'}
DAY={'activity_date','start_time','return_time','travel_mode','end_anchor','budget_cny','interests','radius_km','interest_category_ids','theme_id'}
def invalid(): raise HTTPException(422,'Invalid trip configuration')
def normalize(raw,db):
 if not isinstance(raw,dict) or set(raw)-SHARED-{'days'} or len(json.dumps(raw,ensure_ascii=False))>32000: invalid()
 r={k:raw.get(k) for k in SHARED}
 if not isinstance(r['hotel_id'],str) or len(r['hotel_id'])>80: invalid()
 hotel=db.get(Hotel,r['hotel_id'])
 if not hotel or hotel.status!=1: invalid()
 try:
  start,end=(date.fromisoformat(r[k]) for k in ('check_in','check_out'))
  if any(date.fromisoformat(r[k]).isoformat()!=r[k] for k in ('check_in','check_out')) or not 1<=(end-start).days<=30: invalid()
 except (ValueError,TypeError): invalid()
 if type(r['adults'])!=int or not 1<=r['adults']<=8: invalid()
 days=raw.get('days')
 if not isinstance(days,list) or not 1<=len(days)<=31: invalid()
 normalized=[]; seen=set()
 for item in days:
  if not isinstance(item,dict) or set(item)-DAY: invalid()
  d={k:item.get(k) for k in DAY}; day=d['activity_date']
  theme=d.get('theme_id')
  if theme in ('',None):d.pop('theme_id',None)
  elif not isinstance(theme,str) or theme not in THEMES:invalid()
  try:
   parsed=date.fromisoformat(day)
   if parsed.isoformat()!=day or not start<=parsed<=end: invalid()
  except (ValueError,TypeError): invalid()
  if day in seen: invalid()
  seen.add(day)
  for k in ('start_time','return_time'):
   if d[k]=='': d[k]=None
   if d[k] is not None and (not isinstance(d[k],str) or not re.fullmatch(r'([01]\d|2[0-3]):[0-5]\d',d[k])): invalid()
  if d['start_time'] and d['return_time'] and d['return_time']<=d['start_time']: invalid()
  for k,allowed in [('travel_mode',{'walk','public_transit','taxi','driving','unknown'}),('end_anchor',{'hotel','last_venue','unknown'})]:
   if d[k] in ('',None):d[k]=None
   elif not isinstance(d[k],str) or d[k] not in allowed:invalid()
  for k,upper in [('budget_cny',10000000),('radius_km',100)]:
   if d[k]=='' or d[k] is None:d[k]=None
   elif type(d[k]) not in (int,float) or not math.isfinite(d[k]) or not (0.1 if k=='radius_km' else 0)<=d[k]<=upper:invalid()
  from app.ich_categories import normalize_category_ids
  try:d['interest_category_ids']=normalize_category_ids(d.get('interest_category_ids'))
  except ValueError:invalid()
  interests=d['interests']
  if interests is None or interests=='':d['interests']=[]
  elif not isinstance(interests,list) or len(interests)>20 or any(not isinstance(x,str) or len(x)>100 for x in interests):invalid()
  else:d['interests']=[x.strip() for x in interests if x.strip()]
  normalized.append(d)
 r['days']=sorted(normalized,key=lambda d:d['activity_date']);return r

def configure(row,requirements,language,db):
 r=normalize(requirements,db); old=row.state or {}; same=old.get('language',language)==language and all(old.get('requirements',{}).get(k)==r[k] for k in SHARED)
 olddays={d['activity_date']:d for d in old.get('days',[])}; oldconfigs={d['activity_date']:d for d in old.get('requirements',{}).get('days',[])}
 days=[]
 for config in r['days']:
  previous=olddays.get(config['activity_date']); preserve=same and previous and oldconfigs.get(config['activity_date'])==config
  days.append(deepcopy(previous) if preserve else dict(activity_date=config['activity_date'],version=(previous['version']+1 if previous else 0),state=None))
 revision={key:old[key] for key in ('revision','turns') if key in old}
 anchor=old.get('quick_anchor')
 if anchor and r['hotel_id']==anchor['hotel_id'] and anchor['activity_date'] in {d['activity_date'] for d in days}:
  revision['quick_anchor']=anchor
 row.state=dict(kind='multi_day',language=language,requirements=r,days=days,status='editing',proposal=None,reply='Trip configuration saved.',**revision)
 refresh(row)

def refresh(row):
 s=deepcopy(row.state); ready=all(d['state'] and d['state'].get('status')=='awaiting_confirmation' and d['state'].get('proposal') for d in s['days'])
 s['status']='awaiting_confirmation' if ready else 'partial' if any(d['state'] for d in s['days']) else 'editing'
 s['proposal']=envelope(s) if ready else None
 if ready:
  try:validate_trip_envelope(s['proposal'])
  except Exception:s.update(status='partial',proposal=None)
 row.state=s

def envelope(s):
 first=s['days'][0]['state']['proposal']
 content=dict(schema_version='trip-v1',sop_id='A',language=s['language'],title=plan_title(s['requirements'],s['language']),status='awaiting_confirmation',user_confirmation={'confirmed':False,'version':None},requirements=deepcopy(s['requirements']),hotel=deepcopy(first['hotel']),hotel_price=deepcopy(first.get('hotel_price')),days=[dict(activity_date=d['activity_date'],proposal=deepcopy(d['state']['proposal'])) for d in s['days']])

 content['document']=build_trip_document(content)
 return content

def generate(row,day,body,db):
 s=deepcopy(row.state)
 if s.get('kind')!='multi_day' or s.get('status')=='submitted':raise HTTPException(409,'Trip is not editable')
 child=next((d for d in s['days'] if d['activity_date']==day),None)
 if not child:raise HTTPException(404,'Trip day not found')
 if body.version!=row.version:raise HTTPException(409,'Trip version changed')
 if body.language and body.language!=s['language']:raise HTTPException(409,'Update trip language before generation')
 config=next(d for d in s['requirements']['days'] if d['activity_date']==day)
 r={k:s['requirements'][k] for k in SHARED};r.update(config)
 version=child['version']+1
 from .planner_followup import revise_followup,wants_followup
 previous=child.get('state')
 preview=getattr(body,'preview_only',False)
 if preview:
  s['document_ready']=False
 selected=requested_option(body.message,(previous or {}).get('followup_search')) if preview else None
 if selected and not getattr(body,'followup_venue_id',None):
  body=body.model_copy(update={'followup_venue_id':selected})
 if preview and (getattr(body,'acknowledge_preview',False) or accepts_review(body.message)):
  if not previous or not previous.get('proposal'):
   raise HTTPException(409,'Please prepare the itinerary for this date first.' if s['language']=='en' else '请先初步确认这一天的行程。')
  previous.pop('followup_search',None);previous.pop('revision_notice',None)
  previous['preview_acknowledged']=True
  previous['reply']='I’ll keep the current itinerary.' if s['language']=='en' else '好，保留这一天的当前安排。'
  row.state=s;row.version+=1;refresh(row)
  return
 if getattr(body,'find_followup',False) or getattr(body,'followup_venue_id',None) or wants_followup(body.message):
  state=revise_followup(db,previous or dict(status='editing',requirements=r),body,version,s['language'])
  if (state.get('proposal') or {}).get('version')==version:
   child['version']=version
   if preview:
    state['preview_only']=True
    state['preview_acknowledged']=False
  child['state']=state;row.state=s;row.version+=1;refresh(row)
  return
 if preview and not body.message.strip() and previous and previous.get('proposal'):
  snapshot=previous['proposal']
  price=lookup_stay(db,snapshot['requirements'])
  weather=lookup_weather(snapshot['hotel'],snapshot['requirements'])
  if hotel_booking(price)!=hotel_booking(snapshot['hotel_price']):
   previous['preview_acknowledged']=False
  sections=snapshot['sections']
  rows=with_theme_dining(sections['timeline'],snapshot['requirements'],s['language'])
  updated=PlanEnvelopeV1.model_validate({**snapshot,'hotel_price':price,'weather':weather,
      'sections':{**sections,'timeline':rows}}).model_dump()
  previous.update(proposal=updated,price=price,weather=weather)
  row.state=s;row.version+=1;refresh(row)
  return
 anchor=s.get('quick_anchor')
 if anchor and anchor['activity_date']==day:
  from .quick_trips import replan_selected_day
  if body.message.strip() and previous and previous.get('proposal'):
   previous['reply']=('Update the form or use the adjustment buttons to keep your selected activity.' if s['language']=='en'
                     else '已保留你选中的活动。可在左侧修改条件，也可以使用行程卡上的临时调整。')
   row.state=s;row.version+=1;refresh(row)
   return
  state=replan_selected_day(db,r,anchor,s['language'],version)
  child.update(version=version,state=state);row.state=s;row.version+=1;refresh(row)
  return
 try:state=dict(build_graph(db).invoke(dict(language=s['language'],message=body.message,requirements=r,explicit_requirements=deepcopy({k:r[k] for k in SHARED|{'activity_date'}} if body.message.strip() else r),proposal_version=version,preview_only=preview)))
 except Exception:state=dict(status='unavailable',proposal=None,reply='Day generation unavailable; retry this day.' if s['language']=='en' else '当天方案暂时无法生成，请重试该日期。')
 locked=SHARED|{'activity_date'}
 if any(state.get('requirements',r).get(k)!=r[k] for k in locked):
  state=dict(status='unavailable',requirements=r,proposal=None,reply='Day requirements changed unexpectedly; regenerate.' if s['language']=='en' else '当天需求的酒店或日期归属不一致，请重新生成。')
 state['requirements']={**r,**state.get('requirements',{})}
 if body.message.strip() and state.get('status')=='awaiting_confirmation' and state.get('proposal'):
  updated={k:state['requirements'].get(k) for k in DAY}
  candidate=deepcopy(s['requirements']);candidate['days']=[updated if d['activity_date']==day else d for d in candidate['days']]
  try:
   candidate=normalize(candidate,db);s['requirements']=candidate
  except HTTPException:
   state.update(status='needs_information',proposal=None,reply='Please provide valid day requirements.' if s['language']=='en' else '请补充有效的当天出行需求。')
 if not state.get('proposal') and previous and previous.get('proposal'):
  notice=state.get('reply') or ('The revision did not complete. Your earlier draft is still available.' if s['language']=='en' else '本次修改未完成，已保留原草案。')
  child['state']={**previous,'revision_notice':notice}
  row.state=s;row.version+=1;refresh(row)
  return
 if not state.get('proposal'):
  state['requirements']=r
 elif preview:
  state['preview_only']=True
  state['preview_acknowledged']=False
 child.update(version=version,state=state);row.state=s;row.version+=1;refresh(row)

def finalize_day(row,day,body):
 s=deepcopy(row.state)
 english=s['language']=='en'
 if s.get('status')=='submitted' or body.version!=row.version:
  raise HTTPException(409,'Trip changed or submitted')
 child=next((item for item in s['days'] if item['activity_date']==day),None)
 if child is None:raise HTTPException(404,'Trip day not found')
 if s.get('status')!='awaiting_confirmation' or not all(review_plan(item.get('state'))['ready'] for item in s['days']):
  raise HTTPException(409,'Review each day and resolve the remaining decisions first.' if english else '请先核对每天的行程并确认待决定的事项。')
 state=child['state'];snapshot=state['proposal']
 stale_visit=any(
  theme_visit_profile(card['venue_id'])
  and card.get('visitor_information')!=public_information(card['venue_id'],s['language'],day)
  for card in snapshot['sections']['stop_cards']
 )
 if state.get('preview_only') or stale_visit:
  if any(venue['id'] in retired_ids() for venue in snapshot['venues']):
   raise HTTPException(409,'Regenerate the itinerary: a venue is no longer available.' if english else '有场馆已停用，请重新确认这一天的行程。')
  try:
   proposal=compose_proposal(
    {**state,'language':s['language'],'requirements':snapshot['requirements'],
     'hotel':snapshot['hotel'],'price':snapshot['hotel_price'],'candidates':snapshot['venues'],
     'citations':snapshot['citations'],'weather':snapshot.get('weather'),'proposal_version':child['version']+1},
    schedule_snapshot=snapshot,
   )
  except Exception as error:
   import logging
   logging.getLogger(__name__).warning('Itinerary document generation failed: %s',getattr(error,'category',type(error).__name__))
   raise HTTPException(503,'Document generation failed. The reviewed itinerary is still available.' if english else '策划书生成暂未完成，已保留确认的行程，请重试。') from None
  child['version']+=1
  state.update(proposal=proposal,preview_only=False)
 s['document_ready']=all(not item['state'].get('preview_only') for item in s['days'])
 row.state=s;row.version+=1;refresh(row)

def submit(row,body,db):
 existing=db.query(Plan).filter(Plan.session_id==row.id).first()
 if existing:return existing
 if body.version!=row.version or not body.confirm or row.state.get('status')!='awaiting_confirmation':raise HTTPException(409,'Review all trip days before confirmation')
 if any(d['state'].get('preview_only') for d in row.state['days']):
  raise HTTPException(409,'Generate the itinerary document before saving.')
 s=deepcopy(row.state)
 for child in s['days']:
  state=child['state'];p=deepcopy(state.get('proposal'))
  if state.get('status')!='awaiting_confirmation' or not p or p.get('version')!=child['version']:raise HTTPException(409,'Day draft changed')
  if any(v.get('id') in retired_ids() or v.get('venue_id') in retired_ids() for v in state.get('candidates',[])+p.get('venues',[])):raise HTTPException(409,'Retired venue in draft')
  p.update(status='submitted',user_confirmation=dict(confirmed=True,version=child['version']))
  try:p=PlanEnvelopeV1.model_validate(p).model_dump()
  except Exception:raise HTTPException(409,'Invalid day draft; regenerate')
  child['state']={**state,'proposal':p,'status':'submitted'}
 content=envelope(s);content.update(status='submitted',user_confirmation=dict(confirmed=True,version=row.version))
 try:validate_trip_envelope(content)
 except Exception:raise HTTPException(409,'Trip draft does not match configuration')
 plan=Plan(id=str(uuid4()),user_id=row.user_id,session_id=row.id,version=row.version,content=content,created_at=datetime.now(timezone.utc).isoformat());db.add(plan)
 s.update(status='submitted',proposal=content,plan_id=plan.id,reply='Trip confirmed and submitted.');row.state=s;row.version+=1;return plan

def validate_trip_envelope(content):
 if not isinstance(content,dict) or content.get('schema_version')!='trip-v1' or content.get('sop_id')!='A':raise ValueError('Invalid trip envelope')
 r=content['requirements'];configs=r['days'];days=content['days']
 start,end=date.fromisoformat(r['check_in']),date.fromisoformat(r['check_out'])
 # Saved plans remain valid historical snapshots after the travel dates pass.
 # Current-date checks belong to editable configuration, not the saved contract.
 if not 1<=(end-start).days<=30 or content.get('hotel',{}).get('id')!=r['hotel_id']:raise ValueError('Invalid trip stay')
 if content.get('hotel_price')!=days[0]['proposal'].get('hotel_price'):raise ValueError('Shared price mismatch')
 confirmation=content.get('user_confirmation',{})
 if confirmation.get('confirmed')!=(content.get('status')=='submitted'):raise ValueError('Trip confirmation mismatch')
 if content.get('status')=='submitted' and (type(confirmation.get('version'))!=int or confirmation['version']<1):raise ValueError('Trip confirmation version missing')
 if content.get('language') not in ('zh','en'):raise ValueError('Invalid trip language')
 if len(days)!=len(configs) or not days or len(days)>31 or [d['activity_date'] for d in days]!=sorted(set(d['activity_date'] for d in days)):raise ValueError('Invalid trip dates')
 for config,day in zip(configs,days):
  if not start<=date.fromisoformat(day['activity_date'])<=end:raise ValueError('Day outside stay')
  p=PlanEnvelopeV1.model_validate(day['proposal']).model_dump()
  if p['language']!=content['language']:raise ValueError('Day language mismatch')
  expected={k:r[k] for k in SHARED};expected.update(config)
  if day['activity_date']!=config['activity_date'] or any(p['requirements'].get(k,[] if k=='interest_category_ids' else None)!=v for k,v in expected.items() if v is not None) or p['hotel']['id']!=r['hotel_id'] or p['hotel']!=content['hotel']:raise ValueError('Cross-day requirements mismatch')
  if (content['status']=='submitted')!=(p['status']=='submitted'):raise ValueError('Trip confirmation mismatch')
 if 'document' in content and content['document']!=build_trip_document(content):raise ValueError('Unified trip document differs from snapshots')
 return content
