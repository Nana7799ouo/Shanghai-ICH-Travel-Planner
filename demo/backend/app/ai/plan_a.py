"""SOP A deterministic contract/assembly. No model, network or database writes."""
from __future__ import annotations
from typing import Any,Literal
from math import isfinite,ceil
from hashlib import sha256
from copy import deepcopy
import re
from pydantic import BaseModel,ConfigDict,Field,model_validator
from app.plan_time import utc_iso
from .planner_routing import RoutingSnapshot
from .plan_presentation import plan_title,departure_checks,alternative
from .itinerary_schedule import build_timed_itinerary
from .venue_scheduling import clock_minutes
from .theme_routes import initial_stop, with_theme_dining
from app.venue_operations import public_information,record_for,operations_evidence,theme_visit_profile,visit_checks,CONTACT,CONTACT_EN

def time_window_minutes(start,finish):
    pattern=r'(?:[01]\d|2[0-3]):[0-5]\d'
    if not isinstance(start,str) or not isinstance(finish,str) or not re.fullmatch(pattern,start) or not re.fullmatch(pattern,finish):raise ValueError('Start and end times must use HH:mm')
    def minute(value):return int(value[:2])*60+int(value[3:])
    duration=minute(finish)-minute(start)
    if not 30<=duration<=1439:raise ValueError('End time must be later on the same day with at least 30 minutes')
    return duration

class Contract(BaseModel):
    model_config=ConfigDict(extra='forbid',strict=True)
class Evidence(Contract):
    id:str;venue_id:str|None=None;project_id:str|None=None
    source_type:Literal['local','web'];scope:Literal['venue_identity','venue_culture','project_background','current_service','historical_event','room_quote','routing','venue_operations']
    title:str;url:str;text:str
    published_at:str|None=None;retrieved_at:str|None=None;discovery_method:str|None=None
    provenance:dict[str,Any]=Field(default_factory=dict)
class Claim(Contract):
    id:str;venue_id:str;statement:str;kind:Literal['source_fact','planning_suggestion','unknown'];evidence_ids:list[str];review_status:Literal['pending']='pending'
class Activity(Contract):
    description:str;kind:Literal['planning_suggestion','confirmed_service'];required_service:str|None;evidence_ids:list[str]
class GuideIntroduction(Contract):
    venue_id:str;language:Literal['zh','en'];status:Literal['answered','unavailable','insufficient_local_evidence']
    answer:str;citation_map:dict[str,str];evidence_ids:list[str];generated_at:str
class StopCard(Contract):
    visitor_information:dict[str,Any]|None=None
    guide_introduction:GuideIntroduction|None=None
    venue_id:str;name:str;address:str;cultural_intro:str;recommendation_reason:str;activities:list[Activity];learning_takeaway:str;claim_ids:list[str]
class DurationRange(Contract):
    min:int=Field(ge=0);max:int=Field(ge=0)
    @model_validator(mode='after')
    def order(self):
        if self.min>self.max:raise ValueError('Invalid duration interval')
        return self
class DiningPrice(Contract):
    label:str;amount_cny:float=Field(ge=0,allow_inf_nan=False)
    unit:Literal['set','bag','person'];kind:Literal['offer','estimate']
    source_url:str;valid_through:str|None=None
class DiningStop(Contract):
    id:str;kind:Literal['restaurant','bakery']
    name:str;address:str;cuisine:str;description:str;signature_dishes:list[str]
    prices:list[DiningPrice];booking_note:str;phone:str;source_url:str;signature_source_url:str
class Timeline(Contract):
    step:int=Field(ge=1);type:Literal['travel','visit','activity','dining','break','buffer','return'];label:str
    from_id:str|None;to_id:str|None;start_offset_minutes:int|None=Field(ge=0)
    duration_minutes:int|None=Field(ge=0);duration_status:Literal['official_fixed','suggested','route_queried','estimated','unknown']
    duration_range_minutes:DurationRange|None;basis_ids:list[str]
    booking_note:str|None=None
    dining:DiningStop|None=Field(default=None,exclude_if=lambda value:value is None)
class CostItem(Contract):
    mandatory:bool|None=None
    item_id:str;item_type:Literal['hotel','venue','transport','other'];label:str
    amount:float|None=Field(ge=0,allow_inf_nan=False);currency:str|None;unit:str|None;quantity:float|None=Field(ge=0,allow_inf_nan=False)
    pricing_mode:Literal['fixed','variable','unknown'];status:Literal['quoted','needs_confirmation','unknown'];evidence_ids:list[str]
    checked_at:str|None;assumptions:list[str];source_url:str|None;subtotal_cny:float|None=Field(ge=0,allow_inf_nan=False)
class Costs(Contract):
    items:list[CostItem];known_subtotal_cny:float|None;unknown_items:list[str];total_cny:float|None
class Summary(Contract):
    theme:str;fit_reason:str;conditions:list[str]
class TripConditions(Contract):
    return_time:str|None=None
    date:str|None;start_time:str|None;end_anchor:str;participants:int;time_budget:int;travel_mode:str;hotel_id:str;check_in:str;check_out:str;budget_cny:float|None
class Departure(Contract):
    checks:list[str];alternatives:list[str]
class TimeCheck(Contract):
    known_minutes:int;unknown_segments:list[str];budget_minutes:int;fits_time_budget:bool|None;upper_bound_minutes:int|None
class Sections(Contract):
    summary:Summary;trip_conditions:TripConditions;timeline:list[Timeline];stop_cards:list[StopCard];costs:Costs;departure:Departure;time_check:TimeCheck
class Validation(Contract):
    structural:Literal['passed']='passed';numerical:Literal['passed']='passed';semantic:Literal['pending']='pending'
    feasibility:Literal['unverified','conditional','checked_conditions'];errors:list[str];warnings:list[str]
class Confirmation(Contract):
    confirmed:bool=False;version:int|None=None
class WeatherLocation(Contract):
    latitude:float=Field(ge=-90,le=90,allow_inf_nan=False)
    longitude:float=Field(ge=-180,le=180,allow_inf_nan=False)
    basis:Literal['hotel_area']
class WeatherDaily(Contract):
    weather_code:int|None=Field(ge=0,le=99)
    temp_min_c:float|None=Field(ge=-100,le=70,allow_inf_nan=False)
    temp_max_c:float|None=Field(ge=-100,le=70,allow_inf_nan=False)
    precipitation_probability_pct:float|None=Field(ge=0,le=100,allow_inf_nan=False)
    precipitation_mm:float|None=Field(ge=0,le=3000,allow_inf_nan=False)
    wind_max_kmh:float|None=Field(ge=0,le=500,allow_inf_nan=False)
    @model_validator(mode='after')
    def ordered_temperatures(self):
        if self.weather_code is not None and self.weather_code not in {0,1,2,3,45,48,51,53,55,56,57,61,63,65,66,67,71,73,75,77,80,81,82,85,86,95,96,97,99}:raise ValueError('Unknown WMO weather code')
        if self.temp_min_c is not None and self.temp_max_c is not None and self.temp_min_c>self.temp_max_c:raise ValueError('Invalid weather temperature range')
        return self
class WeatherSnapshot(Contract):
    status:Literal['available','out_of_range','unavailable','missing_date','invalid_location','no_data']
    forecast_date:str|None
    date_basis:Literal['activity_date','check_in']|None
    timezone:Literal['Asia/Shanghai']
    location:WeatherLocation|None
    fetched_at:str|None
    source_name:Literal['Open-Meteo']
    source_url:str
    daily:WeatherDaily|None
    advisory_codes:list[Literal['check_before_departure','rain','heat','cold','wind','storm']]

class PlanEnvelopeV1(Contract):
    routing:RoutingSnapshot|None=None
    weather:WeatherSnapshot|None=None
    language:Literal['en','zh']='zh'
    schema_version:Literal['plan-v1']='plan-v1';sop_id:Literal['A']='A';version:int=Field(ge=1)
    title:str;status:Literal['needs_verification','submitted'];reason_code:str|None=None;generated_at:str
    sections:Sections;evidence:list[Evidence];claims:list[Claim];pending_checks:list[str];validation:Validation;user_confirmation:Confirmation
    hotel:dict[str,Any];requirements:dict[str,Any];venues:list[dict[str,Any]];hotel_price:dict[str,Any];citations:list[dict[str,Any]]
    narrative:str;duration_note:str;cost_note:str
    @model_validator(mode='after')
    def references_and_numbers(self):
        if self.routing:
            route=self.routing
            if route.mode!=(self.requirements.get('travel_mode') or 'unknown'):raise ValueError('Routing mode mismatch')
            ids=[self.hotel['id']]+[v['id'] for v in self.venues]
            if self.requirements.get('end_anchor')=='hotel':ids.append(self.hotel['id'])
            expected=list(zip(ids,ids[1:]))
            pairs=[(leg.from_id,leg.to_id) for leg in route.legs]
            if pairs and pairs!=expected:raise ValueError('Routing leg order mismatch')
            if route.status=='available' and (pairs!=expected or any(leg.status!='available' or leg.duration_seconds is None for leg in route.legs)):raise ValueError('Incomplete available routing')
        if self.weather:
            w=self.weather;r=self.requirements
            expected=r.get('activity_date') or r.get('check_in')
            basis='activity_date' if r.get('activity_date') else 'check_in' if r.get('check_in') else None
            if w.forecast_date is not None and w.forecast_date!=expected:raise ValueError('Weather date mismatch')
            if w.date_basis!=basis:raise ValueError('Weather date basis mismatch')
            if w.location and (w.location.latitude!=self.hotel.get('latitude') or w.location.longitude!=self.hotel.get('longitude')):raise ValueError('Weather location mismatch')
            if w.status=='available' and (not w.daily or not w.location or w.forecast_date!=expected or not w.fetched_at):raise ValueError('Incomplete available weather')
            if w.status=='available' and all(value is None for value in w.daily.model_dump().values()):raise ValueError('Available weather needs a known metric')
            if w.status!='available' and w.daily is not None:raise ValueError('Unavailable weather cannot contain forecast values')
        # The envelope language controls all nested copy budgets, including
        # revalidation when an existing draft is explicitly confirmed.
        for card in self.sections.stop_cards:
            text=' '.join([*([card.cultural_intro] if card.guide_introduction is None else []),card.recommendation_reason,card.learning_takeaway,*[a.description for a in card.activities]])
            length=len(text.split()) if self.language=='en' else len(re.sub(r'\s','',text))
            if length>(1100 if self.language=='en' else 2600):raise ValueError('Final stop card exceeds language copy budget')
        r=self.requirements;trip=self.sections.trip_conditions
        from app.room_combinations import validate_price_combinations
        validate_price_combinations(self.hotel_price,r)
        if r.get('return_time') is not None:
            if r['duration_minutes']!=time_window_minutes(r.get('start_time'),r['return_time']):raise ValueError('Time window and duration mismatch')
        expected_trip={'return_time':r.get('return_time'),'date':r.get('activity_date'),'start_time':r.get('start_time'),'end_anchor':r.get('end_anchor') or 'unknown','participants':r['adults'],'time_budget':r['duration_minutes'],'travel_mode':r.get('travel_mode') or 'unknown','hotel_id':self.hotel['id'],'check_in':r['check_in'],'check_out':r['check_out'],'budget_cny':r.get('budget_cny')}
        if trip.model_dump()!=expected_trip or r['hotel_id']!=self.hotel['id']:raise ValueError('Trip identity and requirements mismatch')
        evidence={item.id:item for item in self.evidence};claims={item.id:item for item in self.claims}
        if len(evidence)!=len(self.evidence) or len(claims)!=len(self.claims):raise ValueError('Duplicate evidence or claim ID')
        venue_ids={venue['id'] for venue in self.venues};identities=venue_ids|{self.hotel['id']}
        if not 1<=len(self.venues)<=3 or len(venue_ids)!=len(self.venues):raise ValueError('Invalid unique stops')
        if [card.venue_id for card in self.sections.stop_cards]!=[venue['id'] for venue in self.venues]:raise ValueError('Stop order/membership mismatch')
        for claim in self.claims:
            if claim.venue_id not in venue_ids or not claim.evidence_ids:raise ValueError('Invalid claim venue/source')
            for id in claim.evidence_ids:
                if id not in evidence or evidence[id].venue_id!=claim.venue_id or evidence[id].scope not in ('venue_culture','project_background','historical_event','venue_operations'):raise ValueError('Claim evidence belongs to another scope/venue')
        for card in self.sections.stop_cards:
            if card.venue_id not in venue_ids or any(id not in claims or claims[id].venue_id!=card.venue_id for id in card.claim_ids):raise ValueError('Invalid stop claim ownership')
            intro=card.guide_introduction
            if intro:
                from .planner_guides import plan_guide_body
                if intro.venue_id!=card.venue_id or intro.language!=self.language or card.cultural_intro not in (intro.answer,plan_guide_body(intro.answer)):raise ValueError('Guide introduction identity/content mismatch')
                if set(intro.evidence_ids)!=set(intro.citation_map.values()) or any(id not in evidence or evidence[id].venue_id!=card.venue_id for id in intro.evidence_ids):raise ValueError('Invalid guide citation ownership')
                if intro.status=='answered':
                    if not intro.evidence_ids or not any(evidence[id].source_type=='local' for id in intro.evidence_ids):raise ValueError('Guide needs local evidence')
                    for token in re.findall(r'\[([^\]\n]+)\](?!\()',intro.answer):
                        if token not in intro.citation_map and token not in ('建议','策划建议','待确认','资料不足'):raise ValueError('Unknown guide citation token')
                    for original,id in intro.citation_map.items():
                        if '['+original+']' not in intro.answer or evidence[id].provenance.get('guide_source_id')!=original:raise ValueError('Guide citation map mismatch')
                    if self.language=='en' and re.search(r'[\u4e00-\u9fff]',re.sub(r'\[[^]]+\]','',intro.answer)):raise ValueError('English guide contains Chinese prose')
                elif intro.evidence_ids:raise ValueError('Unavailable guide cannot claim evidence')
            for activity in card.activities:
                if activity.kind!='planning_suggestion' or activity.required_service is not None:raise ValueError('Unverified current service cannot be an executable activity')
                if any(id not in evidence or evidence[id].venue_id!=card.venue_id for id in activity.evidence_ids):raise ValueError('Invalid activity source')
        offset=0
        for step,item in enumerate(self.sections.timeline,1):
            if item.step!=step:raise ValueError('Timeline steps must be consecutive')
            if item.start_offset_minutes!=offset:raise ValueError('Offsets must remain unknown after an unknown segment')
            if item.from_id is not None and item.from_id not in identities or item.to_id is not None and item.to_id not in identities:raise ValueError('Invented timeline identity')
            if any(id not in evidence for id in item.basis_ids):raise ValueError('Unknown timeline source')
            if item.type=='dining':
                if (item.dining is None or item.label!=item.dining.name or item.from_id is None
                    or item.from_id!=item.to_id or item.duration_status!='suggested' or not item.duration_minutes):
                    raise ValueError('Invalid dining stop')
            elif item.dining is not None:raise ValueError('Dining details belong to dining rows')
            if item.type=='activity':
                source=evidence[item.basis_ids[0]] if len(item.basis_ids)==1 else None
                if (not source or source.scope!='current_service' or source.venue_id not in venue_ids
                    or source.venue_id!=item.from_id or item.from_id!=item.to_id
                    or item.label!=source.title or not item.booking_note or item.booking_note!=source.text
                    or item.duration_status!='suggested' or item.duration_minutes!=source.provenance.get('duration_minutes')
                    or offset is None or not r.get('start_time')):
                    raise ValueError('Activity needs a venue-owned appointment source and proposed time')
                start=clock_minutes(r['start_time'])+offset
                latest_entry=source.provenance.get('latest_entry')
                if ((latest_entry is not None and start>latest_entry)
                    or not any(lo<=start and start+item.duration_minutes<=hi for lo,hi in source.provenance.get('windows',[]))):
                    raise ValueError('Activity falls outside its published appointment window')
            elif item.booking_note is not None:
                raise ValueError('Booking notes belong to activity rows')
            if item.type in ('travel','return') and item.duration_status not in ('unknown','estimated','route_queried'):raise ValueError('Traffic needs actual routing or explicit estimate')
            if item.duration_status=='route_queried':
                matches=[leg for leg in self.routing.legs if leg.from_id==item.from_id and leg.to_id==item.to_id and leg.status=='available'] if self.routing else []
                expected_basis=['ROUTE-'+str(self.routing.legs.index(matches[0])+1)] if len(matches)==1 else []
                if item.basis_ids!=expected_basis:raise ValueError('Routing source must match leg')
                if expected_basis:
                    source=evidence[expected_basis[0]]
                    if source.provenance!={'mode':self.routing.mode,'from_id':item.from_id,'to_id':item.to_id,'duration_seconds':matches[0].duration_seconds}:raise ValueError('Routing provenance mismatch')
                if len(matches)!=1 or matches[0].duration_seconds is None or item.duration_minutes!=ceil(matches[0].duration_seconds/60):raise ValueError('Routing duration must match actual leg')
            if item.duration_status=='route_queried' and not any(evidence[id].scope=='routing' for id in item.basis_ids):raise ValueError('Queried traffic needs routing evidence')
            if item.duration_status=='unknown':
                if item.duration_minutes is not None or item.duration_range_minutes is not None:raise ValueError('Unknown duration must be null')
                offset=None
            elif item.duration_status=='estimated':
                if item.duration_range_minutes is None:raise ValueError('Estimated duration needs a range')
                if offset is not None:offset+=item.duration_range_minutes.max
            else:
                if item.duration_minutes is None:raise ValueError('Known/suggested duration needs minutes')
                if offset is not None:offset+=item.duration_minutes
        check,feasibility=calculate_time(self.sections.timeline,self.requirements['duration_minutes'])
        if self.sections.time_check.model_dump()!=check:raise ValueError('Time totals do not match timeline')
        if self.validation.feasibility!=feasibility:raise ValueError('Invalid feasibility state')
        items=self.sections.costs.items
        for item in items:
            if any(id not in evidence for id in item.evidence_ids):raise ValueError('Unknown cost source')
            expected=None
            if item.amount is not None and item.quantity is not None and item.currency=='CNY' and item.pricing_mode=='fixed' and item.status=='quoted' and item.unit and item.evidence_ids:expected=round(item.amount*item.quantity,2)
            if item.subtotal_cny!=expected:raise ValueError('Unknown quantities/units cannot produce subtotals')
        subtotals=[item.subtotal_cny for item in items if item.subtotal_cny is not None]
        known=round(sum(subtotals),2) if subtotals else None
        total=known if len(subtotals)==len(items) and items else None
        if self.sections.costs.known_subtotal_cny!=known or self.sections.costs.total_cny!=total:raise ValueError('Incorrect cost total')
        if self.sections.costs.unknown_items!=[item.label for item in items if item.subtotal_cny is None and not item.item_id.startswith('ROUTE-COST-')]:raise ValueError('Unknown costs must be listed')
        if (self.status=='submitted')!=self.user_confirmation.confirmed:raise ValueError('Submission requires explicit confirmation')
        if self.user_confirmation.confirmed and self.user_confirmation.version!=self.version:raise ValueError('Confirmation version mismatch')
        return self

def calculate_time(timeline,budget):
    rows=[row if isinstance(row,Timeline) else Timeline.model_validate(row) for row in timeline]
    known=0;upper=0;unknown=[];estimated=False
    for row in rows:
        if row.duration_status=='unknown':unknown.append(row.label);continue
        if row.duration_status=='estimated':
            if row.duration_range_minutes is None:raise ValueError('Estimated duration requires an interval')
            estimated=True;upper+=row.duration_range_minutes.max
        else:
            if row.duration_minutes is None:raise ValueError('Missing duration')
            known+=row.duration_minutes;upper+=row.duration_minutes
    return {'known_minutes':known,'unknown_segments':unknown,'budget_minutes':budget,'fits_time_budget':False if upper>budget else None if unknown else True,'upper_bound_minutes':None if unknown else upper},('unverified' if unknown else 'conditional' if estimated or any(row.duration_status=='suggested' for row in rows) else 'checked_conditions')

def _evidence(venues,citations):
    result=[];seen=set()
    for venue in venues:
        for raw in venue.get('knowledge',[]):
            if not all(isinstance(raw.get(key),str) and raw[key].strip() for key in ('id','title','url','text')):raise ValueError('Incomplete cultural source')
            if raw.get('venue_id') not in (None,'',venue['id']):raise ValueError('Cross-venue evidence')
            scope=raw.get('scope','venue_direct')
            if scope=='general_project_background':
                if raw.get('related_venue_id')!=venue['id'] or raw.get('association_basis')!='verified_classification_project_code':raise ValueError('Unverified project association')
                scope='project_background'
            elif scope in ('venue_direct','venue_culture'):scope='venue_culture'
            elif scope not in ('historical_event',):raise ValueError('Unsupported cultural evidence scope')
            if raw['id'] in seen:raise ValueError('Duplicate source ID')
            seen.add(raw['id'])
            result.append({'id':raw['id'],'venue_id':venue['id'],'project_id':raw.get('project_id') or None,'source_type':raw.get('source_type','local'),'scope':scope,'title':raw['title'],'url':raw['url'],'text':raw['text'][:2500],'published_at':raw.get('published_at'),'retrieved_at':raw.get('retrieved_at') or raw.get('acquired_at'),'discovery_method':raw.get('discovery_method'),'provenance':{key:raw[key] for key in ('source_id','association_basis','related_venue_id') if raw.get(key)}})
    return result

def build_plan_a(requirements,hotel,venues,hotel_price,citations,copy,venue_retrieval,generated_at,version=1,language='zh',weather=None,routing=None,guide_introductions=None,extension=None,schedule_snapshot=None,preserved_plan=None):
    requirements=deepcopy(requirements);
    if requirements.get('return_time') is not None:
        requirements['duration_minutes']=time_window_minutes(requirements.get('start_time'),requirements['return_time'])
        if not requirements.get('end_anchor'):requirements['end_anchor']='hotel'
    venues=deepcopy(venues);hotel=deepcopy(hotel);price=deepcopy(hotel_price)
    if not 1<=len(venues)<=3 or len({v['id'] for v in venues})!=len(venues):raise ValueError('SOP A needs one to three unique venues')
    prior,extension_rows=extension if extension is not None else (preserved_plan,None)
    venue_ids={venue['id'] for venue in venues}
    preserved={card['venue_id']:card for card in prior['sections']['stop_cards'] if card['venue_id'] in venue_ids} if prior else {}
    added_venues=[venue for venue in venues if venue['id'] not in preserved]
    evidence=[deepcopy(item) for item in prior['evidence'] if item['scope'] not in ('routing','current_service') and item['venue_id'] in preserved] if prior else []
    evidence.extend(_evidence(added_venues,citations))
    operations={v['id']:operations_evidence(v['id']) for v in venues}
    theme_visits={v['id']:theme_visit_profile(v['id']) for v in venues}
    for venue in added_venues:
        operation=operations[venue['id']]
        if operation:evidence.append({key:operation[key] for key in ('id','venue_id','project_id','source_type','scope','title','url','text','retrieved_at','provenance')})
        visit=theme_visits[venue['id']]
        if visit:
            source=next(link for link in visit['links'] if link.get('admissionSource'))
            lang=int(language=='en')
            evidence.append(dict(
                id='VISIT-'+venue['id'], venue_id=venue['id'], source_type='web',
                scope='venue_operations', title=source['label'][lang], url=source['url'],
                text=' '.join(visit[key][lang] for key in ('admission','priceNote')),
                retrieved_at=visit['checkedOn'],
            ))
    by_venue={v['id']:{e['id'] for e in evidence if e['venue_id']==v['id']} for v in venues}
    cards_by_id={card['venue_id']:card for card in copy['stop_cards']}
    if len(cards_by_id)!=len(copy['stop_cards']) or set(cards_by_id)!={v['id'] for v in added_venues}:raise ValueError('Model stop IDs must match actual candidates')
    cards=deepcopy(list(preserved.values()))
    claims=[deepcopy(item) for item in prior['claims'] if item['venue_id'] in preserved] if prior else []
    for venue in added_venues:
        index=next(index for index,item in enumerate(venues,1) if item['id']==venue['id'])
        text=cards_by_id[venue['id']];ids=text['source_ids']
        if not ids or len(ids)!=len(set(ids)) or not set(ids)<=by_venue[venue['id']]:raise ValueError('Unknown/foreign cultural evidence ID')
        if not any(e['scope']=='venue_culture' and e['venue_id']==venue['id'] and e['id'] in ids for e in evidence):raise ValueError('Project or operations background alone cannot support a stop')
        intro=None;cultural_intro=text['cultural_intro'];claim_ids=list(ids)
        if guide_introductions is not None:
            from .planner_guides import guide_attachment,plan_guide_body
            intro,guide_evidence=guide_attachment(venue['id'],guide_introductions[venue['id']],language)
            evidence.extend(guide_evidence);cultural_intro=plan_guide_body(intro['answer']) if intro['status']=='answered' else intro['answer']
            claim_ids=list(dict.fromkeys([*ids,*intro['evidence_ids']]))
            if operations[venue['id']]:claim_ids=list(dict.fromkeys([*claim_ids,operations[venue['id']]['id']]))
        claim_id=f'CLAIM-{version}-{index}'
        claims.append({'id':claim_id,'venue_id':venue['id'],'statement':cultural_intro,'kind':'unknown' if intro and intro['status']!='answered' else 'source_fact','evidence_ids':claim_ids,'review_status':'pending'})
        # Keep grounded, venue-specific visit suggestions; never promote them to booked services.
        activities=deepcopy(text.get('activities') or [{'description':('Explore the venue and its cultural stories; confirm access before visiting.' if language=='en' else '参观展馆，了解相关技艺与文化故事；到访前确认开放。'),'kind':'planning_suggestion','required_service':None,'evidence_ids':ids}])
        cards.append({'venue_id':venue['id'],'name':venue['name'],'address':venue['address'],'cultural_intro':cultural_intro,'guide_introduction':intro,'recommendation_reason':text['recommendation_reason'],'activities':activities,'learning_takeaway':text['learning_takeaway'],'claim_ids':[claim_id],'visitor_information':public_information(venue['id'],language,requirements.get('activity_date'))})
    ordered_cards={card['venue_id']:card for card in cards}
    cards=[ordered_cards[venue['id']] for venue in venues]
    route=RoutingSnapshot.model_validate(routing) if routing is not None else None
    route_minutes={}
    if route:
        for index,leg in enumerate(route.legs,1):
            if leg.status=='available' and leg.duration_seconds is not None:
                id='ROUTE-'+str(index);route_minutes[(leg.from_id,leg.to_id)]=(ceil(leg.duration_seconds/60),id)
                route_snapshot=schedule_snapshot or (prior if index<=len(preserved) else None)
                old_source=next((item for item in route_snapshot['evidence'] if item['id']==id),None) if route_snapshot else None
                provenance={'mode':route.mode,'from_id':leg.from_id,'to_id':leg.to_id,'duration_seconds':leg.duration_seconds}
                if not old_source or old_source['provenance']!=provenance or (leg.fetched_at and old_source['retrieved_at']!=leg.fetched_at):
                    old_source=dict(id=id,venue_id=None,project_id=None,source_type='web',scope='routing',title='AMap route reference',url=route.source_url,text=f'{leg.from_id} to {leg.to_id}: {leg.duration_seconds} seconds; {leg.distance_m} metres.',published_at=None,retrieved_at=leg.fetched_at or route.fetched_at,discovery_method='route_api',provenance=provenance)
                evidence.append(deepcopy(old_source))
    budget=requirements['duration_minutes'];remaining=max(0,budget-sum(minutes for minutes,_ in route_minutes.values()))
    rows=[];offset=0;previous=hotel['id']
    def add(type,label,from_id,to_id,minutes,status,basis):
        nonlocal offset
        rows.append({'step':len(rows)+1,'type':type,'label':label,'from_id':from_id,'to_id':to_id,'start_offset_minutes':offset,'duration_minutes':minutes,'duration_status':status,'duration_range_minutes':None,'basis_ids':basis})
        offset=None if minutes is None or offset is None else offset+minutes
    theme_note=None
    if not schedule_snapshot and extension_rows is None and requirements.get('start_time') and requirements.get('theme_id'):
        start=clock_minutes(requirements['start_time'])
        stop,theme_note=initial_stop(requirements,language,start,start+budget)
        if stop:
            arrival,duration,label=stop
            if arrival>start:add('buffer','Flexible buffer' if language=='en' else '可调整缓冲',previous,previous,arrival-start,'suggested',[])
            add('break',label,previous,previous,duration,'suggested',[])
            remaining=max(0,remaining-offset)
    visit_total=int(remaining*.75);buffer=remaining-visit_total
    for index,venue in enumerate(venues):
        travel=route_minutes.get((previous,venue['id']))
        add('travel',(('Route reference at query time' if language=='en' else '查询时刻路线参考') if travel else ('Travel route and duration require verification' if language=='en' else '交通待路网核实')),previous,venue['id'],travel[0] if travel else None,'route_queried' if travel else 'unknown',[travel[1]] if travel else [])
        minutes=visit_total//len(venues)+(1 if index<visit_total%len(venues) else 0)
        if minutes>0:add('visit',venue['name']+(' · Explore the venue and its heritage (suggested)' if language=='en' else ' · 参观展馆，品味非遗文化（建议）'),venue['id'],venue['id'],minutes,'suggested',cards[index]['activities'][0]['evidence_ids'])
        previous=venue['id']
    if buffer>0:add('buffer',('Adjustable buffer' if language=='en' else '可调整缓冲'),previous,previous,buffer,'suggested',[])
    anchor=requirements.get('end_anchor') or 'unknown'
    back=route_minutes.get((previous,hotel['id']))
    if anchor=='hotel':add('return',('Return transport to hotel requires verification' if language=='en' else '返酒店交通待核实'),previous,hotel['id'],back[0] if back else None,'route_queried' if back else 'unknown',[back[1]] if back else [])
    elif anchor=='user_specified':add('return',('Provide the final destination address' if language=='en' else '用户终点地址待补充'),previous,None,None,'unknown',[])
    scheduling_checks=[]
    if schedule_snapshot:
        timed=(deepcopy(schedule_snapshot['sections']['timeline']),
               [deepcopy(item) for item in schedule_snapshot['evidence'] if item['scope']=='current_service'],
               schedule_snapshot['sections']['departure']['checks'])
    else:
        timed=(extension_rows,[deepcopy(item) for item in prior['evidence'] if item['scope']=='current_service' and any(item['id'] in row['basis_ids'] for row in extension_rows)],[]) if extension_rows is not None else build_timed_itinerary(requirements,hotel,venues,cards,route_minutes,generated_at,language)
    if timed is not None:
        rows, activity_sources, scheduling_checks=timed
        evidence.extend(activity_sources)
    elif requirements.get('start_time') and requirements.get('activity_date') and any(
        row['duration_status']=='unknown' for row in rows if row['type'] in ('travel','return')
    ):
        scheduling_checks.append(
            'Confirm travel times before setting venue or activity times. Allow for lunch between noon and 14:00.'
            if language=='en' else '路线时长未齐，请核实后再确定场馆与项目时间，午餐休整预留在12:00–14:00附近。'
        )
    if timed is None and theme_note:
        scheduling_checks.append(theme_note)
    rows=with_theme_dining(rows,requirements,language)
    time_check,feasibility=calculate_time(rows,budget)
    items=[]
    def cost(id,type,label,amount=None,currency=None,unit=None,status='unknown',evidence_ids=None,checked=None,source=None,assumptions=None):
        items.append({'item_id':id,'item_type':type,'label':label,'amount':amount,'currency':currency,'unit':unit,'quantity':None,'pricing_mode':'variable' if status=='quoted' else 'unknown','status':status,'evidence_ids':evidence_ids or [],'checked_at':checked,'assumptions':assumptions or [],'source_url':source,'subtotal_cny':None})
    # Reference allocations remain unselected; the shared hotel_price combinations
    # carry all occupancy and quote-unit calculations, never a silently chosen room.
    cost('HOTEL','hotel',('Hotel room and multi-room combinations are reference options; none selected' if language=='en' else '酒店房型与多房组合为参考选项，尚未选择'),assumptions=[('Review room options and combinations; confirm availability and final charges with the hotel.' if language=='en' else '请核对hotel_price.room_options及combinations；库存与最终结算需官网确认。')])
    for venue in venues:
        if prior and venue not in added_venues:
            ids={'VENUE-'+venue['id'],'ACTIVITY-'+venue['id']}
            items.extend(deepcopy([item for item in prior['sections']['costs']['items'] if item['item_id'] in ids]))
            continue
        visit=theme_visits[venue['id']]
        facts=record_for(venue['id']);admission=facts['admission'] if facts else {};state=admission.get('status')
        if visit or (state in ('free','paid') and operations[venue['id']]):
            amount=visit['adultPrice'] if visit else admission.get('amount_cny',0.0)
            source_id='VISIT-'+venue['id'] if visit else operations[venue['id']]['id']
            checked=visit['checkedOn'] if visit else facts['as_of_date']
            cost('VENUE-'+venue['id'],'venue',venue['name']+(' admission reference' if language=='en' else '参观门票参考'),amount=amount,currency='CNY',unit='person',status='quoted',evidence_ids=[source_id],checked=checked,assumptions=[('Adult reference; eligibility and current ticket policy: '+CONTACT_EN) if language=='en' else '按成人参考价；优惠资格及现行票价'+CONTACT+'。'])
            items[-1].update(mandatory=amount>0,quantity=float(requirements['adults']),pricing_mode='fixed',subtotal_cny=round(amount*requirements['adults'],2))
        else:cost('VENUE-'+venue['id'],'venue',venue['name']+(': admission charges — '+CONTACT_EN if language=='en' else '：参观收费'+CONTACT))
        # Optional experiences are never silently purchased or treated as free.
        cost('ACTIVITY-'+venue['id'],'other',venue['name']+(': optional activities and charges — '+CONTACT_EN if language=='en' else '：可选活动内容及费用'+CONTACT))
    cost('TRANSPORT','transport',('Transport routes and fares require verification' if language=='en' else '交通费用待路网与计价核实'))
    if route:
        for index,leg in enumerate(route.legs,1):
            fare=leg.cost.transit_fare_cny if route.mode=='public_transit' else leg.cost.taxi_fare_cny if route.mode=='taxi' else leg.cost.tolls_cny if route.mode=='driving' else None
            if fare is not None:
                reference=round(fare*requirements['adults'],2) if route.mode=='public_transit' else fare
                note=(f'Adult transit reference for {requirements["adults"]} adults: CNY {reference}; actual tickets require confirmation.' if route.mode=='public_transit' else f'Per-vehicle taxi reference: CNY {reference}; vehicle capacity and number of cars unconfirmed.' if route.mode=='taxi' else f'Tolls reference only: CNY {reference}; excludes other driving costs.')
                if language=='zh':note=(f'{requirements["adults"]}位成人公交参考合计{reference}元，实际票价待核实。' if route.mode=='public_transit' else f'出租车每车参考{reference}元，车辆容量及实际用车数量待核实。' if route.mode=='taxi' else f'仅道路通行费参考{reference}元，不代表完整自驾费用。')
                cost('ROUTE-COST-'+str(index),'transport',note,amount=fare,currency='CNY',unit='adult' if route.mode=='public_transit' else 'vehicle',status='quoted',evidence_ids=[route_minutes[(leg.from_id,leg.to_id)][1]] if (leg.from_id,leg.to_id) in route_minutes else [],checked=leg.fetched_at or route.fetched_at,source=route.source_url,assumptions=[note])
    unknown=[item['label'] for item in items if item['subtotal_cny'] is None and not item['item_id'].startswith('ROUTE-COST-')]
    checks=list(dict.fromkeys(departure_checks(venues,requirements,language)+scheduling_checks))
    payload={'routing':deepcopy(routing),'weather':deepcopy(weather),'language':language,'schema_version':'plan-v1','sop_id':'A','version':version,'title':plan_title(requirements,language,copy['theme']),'status':'needs_verification','reason_code':None,'generated_at':utc_iso(generated_at),'sections':{'summary':{'theme':copy['theme'],'fit_reason':copy['fit_reason'],'conditions':[('Draft pending verification; cultural claims have not completed semantic review.' if language=='en' else '当前为待核实草案，文化事实语义审查尚未完成。'),('Visit activities are suggestions; confirm any classes, demonstrations or performances before booking.' if language=='en' else '参观活动为行程建议；课程、示范与演出以场馆确认为准。')]},'trip_conditions':{'return_time':requirements.get('return_time'),'date':requirements.get('activity_date'),'start_time':requirements.get('start_time'),'end_anchor':anchor,'participants':requirements['adults'],'time_budget':budget,'travel_mode':requirements.get('travel_mode') or 'unknown','hotel_id':hotel['id'],'check_in':requirements['check_in'],'check_out':requirements['check_out'],'budget_cny':float(requirements['budget_cny']) if requirements.get('budget_cny') is not None else None},'timeline':rows,'stop_cards':cards,'costs':{'items':items,'known_subtotal_cny':round(sum(item['subtotal_cny'] for item in items if item['subtotal_cny'] is not None),2) if any(item['subtotal_cny'] is not None for item in items) else None,'unknown_items':unknown,'total_cny':None},'departure':{'checks':checks,'alternatives':[alternative(language)]},'time_check':time_check},'evidence':evidence,'claims':claims,'pending_checks':checks+unknown,'validation':{'structural':'passed','numerical':'passed','semantic':'pending','feasibility':feasibility,'errors':[],'warnings':[('Travel durations are unknown; overall time feasibility remains unconfirmed.' if language=='en' else '交通时长未知，尚不能判断总时长是否足够。'),('Unknown charges or quantities prevent an all-inclusive total.' if language=='en' else '尚有未知费用或数量，不能计算全包总额。')]},'user_confirmation':{'confirmed':False,'version':None},'hotel':hotel,'requirements':requirements,'venues':venues,'hotel_price':price,'citations':deepcopy(citations),'narrative':'\n\n'.join(card['cultural_intro'] for card in cards),'duration_note':('Visit durations and buffer are suggestions; travel is unverified and straight-line distances are not converted to minutes.' if language=='en' else '停留与缓冲为程序建议，交通未核实，不将直线距离换算为分钟。'),'cost_note':('Review the room and multi-room reference quotes. None is selected; unknown charges are not zero and the total remains unconfirmed.' if language=='en' else '酒店费用请对照统一房型和多房组合参考报价；尚未选择，未知费用不按零计算，总额待确认。')}
    if remaining<len(venues):payload['validation']['warnings'].append('The remaining time cannot accommodate meaningful visits; adjust the itinerary.' if language=='en' else '剩余时间不足以安排有效停留，请调整行程。')
    if not time_check['unknown_segments']:
        payload['duration_note']='Route durations are references at query time and do not guarantee future traffic.' if language=='en' else '路线时长为查询时刻参考，不保证未来交通状况。'
        payload['sections']['departure']['checks']=[c for c in checks if c not in ('Provide a start time; unknown travel prevents a confirmed schedule.','补充开始时间；未知交通之后无法给出确定钟点。')]
        if not requirements.get('start_time'):payload['sections']['departure']['checks'].append('Provide a start time; recheck routes before departure.' if language=='en' else '请补充开始时间，并在出发前重新核实路线。')
        payload['validation']['warnings']=[w for w in payload['validation']['warnings'] if w not in ('Travel durations are unknown; overall time feasibility remains unconfirmed.','交通时长未知，尚不能判断总时长是否足够。')]
    payload['pending_checks']=payload['sections']['departure']['checks']+unknown
    if time_check['fits_time_budget'] is False:payload['validation']['warnings'].append('Required travel exceeds the available time budget.' if language=='en' else '必要交通已超出可用总时长，请调整范围或行程。')
    return PlanEnvelopeV1.model_validate(payload).model_dump()
