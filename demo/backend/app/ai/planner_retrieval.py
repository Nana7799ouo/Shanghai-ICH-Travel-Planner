"""Small, bounded venue-evidence retrieval for planning, independent of guide UI.
Only plain public venue snapshots reach workers. No model generation occurs here.
"""
from concurrent.futures import ThreadPoolExecutor,wait
from threading import BoundedSemaphore
import json,re,time
from .providers import DEMO
from .knowledge import retrieve,_guide_project_context
from .web_retrieval import retrieve_web
from app.retirement import retired_ids
from app.ich_categories import CATEGORY_NAMES,normalize_category_ids,inferred_categories

TOTAL_WAIT=26.0
LOCAL_HEAD_START=2.0
SHORTLIST_LIMIT=3
_LOCAL_POOL=ThreadPoolExecutor(max_workers=2,thread_name_prefix='planner-local')
_WEB_POOL=ThreadPoolExecutor(max_workers=6,thread_name_prefix='planner-web')
_LOCAL_SLOTS=BoundedSemaphore(2)
_WEB_SLOTS=BoundedSemaphore(6)

def _submit(pool,slots,fn,*args):
    if not slots.acquire(blocking=False):return None
    def run():
        try:return fn(*args)
        finally:slots.release()
    try:return pool.submit(run)
    except RuntimeError:slots.release();return None

def _metadata():
    def read(path,default):
        try:return json.loads(path.read_text(encoding='utf-8-sig'))
        except (OSError,ValueError):return default
    classification=read(DEMO/'data/venue_classification.json',{})
    if not isinstance(classification,dict):classification={}
    rows={row['venue_id']:row for row in classification.get('venues',[]) if isinstance(row,dict) and row.get('venue_id')}
    taxonomy={row['id']:row['name'] for row in classification.get('categories',[]) if isinstance(row,dict) and row.get('id')}
    documents=read(DEMO/'data/knowledge_processed/documents.json',[])
    documents=[doc for doc in documents if isinstance(doc,dict)] if isinstance(documents,list) else []
    return rows,taxonomy,documents

def _interest_text(interests):
    return ' '.join(str(item) for item in interests if isinstance(item,str))[:500] if isinstance(interests,list) else str(interests or '')[:500]

def _score(venue,question,records,taxonomy,documents):
    row=records.get(venue['id'],{})
    text=venue['name']
    if row.get('status')=='verified':
        text+=' '+' '.join(taxonomy.get(id,'') for id in row.get('category_ids',[]))
        text+=' '+' '.join(CATEGORY_NAMES.get(id,('',''))[1] for id in row.get('category_ids',[]))
        codes=set(row.get('project_codes',[]))
        text+=' '+' '.join(doc.get('title','') for doc in documents if doc.get('kind')=='project_culture' and doc.get('project_id') in codes)
        text+=' '+' '.join(item.get('excerpt','') for item in row.get('evidence',[]) if isinstance(item,dict) and 'name_inference' not in item.get('title','').lower())
    from .bilingual import resource_display,localize_evidence
    text+=' '+resource_display('venue',venue['id'],venue['name'],'','en').get('name','')
    codes=set(row.get('project_codes',[])) if row.get('status')=='verified' else set()
    text+=' '+' '.join(resource_display('project',code,'','','en').get('name','') for code in codes)
    english_docs=localize_evidence([d for d in documents if d.get('venue_id')==venue['id'] or d.get('project_id') in codes],'en')
    text+=' '+' '.join(str(d.get('title',''))+' '+str(d.get('text','')) for d in english_docs)
    text=text.casefold();question=question.casefold()
    terms=[term.strip() for term in re.split(r'[\s、，,；;/和及]+',question) if len(term.strip())>=2 or term.strip() in {'茶','瓷','戏','琴','香','药','绣','笔','墨','漆','舞'}][:12]
    matches=[term for term in terms if term not in {'i','am','in','the','and','interested','interest','want','to','see','visit','a','an','of','for','with'} and (re.search(r'(?<![a-z])'+re.escape(term)+r'(?![a-z])',text) if re.fullmatch(r'[a-z]+',term) else term in text)]
    return len(matches),matches

def nearby_categories(nearby,records,taxonomy):
    groups=[]
    for id,name in taxonomy.items():
        venues=[v for v in nearby.values() if records.get(v['id'],{}).get('status')=='verified' and id in records[v['id']].get('category_ids',[])]
        if not venues:continue
        venues.sort(key=lambda v:(v['distance_km'],v['id']))
        groups.append(dict(id=id,name=name,name_en=CATEGORY_NAMES.get(id,(name,name))[1],venue_count=len(venues),venues=[{key:v.get(key) for key in ('id','name','address','distance_km')} for v in venues[:2]]))
    return sorted(groups,key=lambda g:(g['venues'][0]['distance_km'],g['id']))

def _specific_question(interests,category_ids):
    labels={name.casefold() for id in category_ids for name in CATEGORY_NAMES.get(id,())}
    values=interests if isinstance(interests,list) else [str(interests or '')]
    values=[v for v in values if isinstance(v,str) and v.strip().casefold() not in labels]
    question=' '.join(values).strip()
    generic={'culture','cultural','heritage','traditional','craft','crafts','family','children','kids','elderly','seniors','adults','trip','travel','activities','activity','fun','i','am','interested','in','the','and','want','to','see','visit','a','an','of','for','with','please','like','带小孩出游','有老人陪同','文化','非遗','传统','亲子','家庭','老人','小孩','活动','文化探索'}
    terms=[term for term in re.split(r'[\s、，,；;/]+',question) if term.casefold() not in generic and (len(term)>=2 or term in {'茶','瓷','戏','琴','香','药','绣','笔','墨','漆','舞'})]
    return ' '.join(terms)

def _direct(raw,venue,source):
    if not isinstance(raw,dict) or not all(isinstance(raw.get(key),str) and raw[key].strip() for key in ('id','title','url','text')):return None
    if not raw['url'].startswith(('https://','http://')):return None
    if raw.get('venue_id') and raw['venue_id']!=venue['id']:return None
    if raw.get('scope')=='general_project_background' or raw.get('kind') in ('project_culture','registry','venue_project_link'):return None
    # Local material requires an exact venue ID; public fetch is scoped by input
    # snapshot and its target-name paragraph extraction, not by model inference.
    if source=='local' and raw.get('venue_id')!=venue['id']:return None
    return {**raw,'venue_id':venue['id'],'source_type':source,'scope':'venue_direct','text':raw['text'][:2500]}

def empty_result_reason(nearby,records,scored,local_status,statuses,selected):
    """Classify only empty results; incomplete checks never prove absence."""
    if not nearby:return 'no_venues_in_radius'
    failed=local_status not in ('ok','empty') or any(r.get('web') not in ('ok','empty') or not r.get('searched') for r in statuses)
    if failed:return 'retrieval_failed'
    complete=len(selected)==len(nearby) and len(statuses)==len(selected)
    verified=all(records.get(id,{}).get('status')=='verified' for id in nearby)
    if complete and verified and local_status=='empty' and all(r.get('web')=='empty' for r in statuses) and not any(scored[id][0] for id in nearby):return 'no_interest_match'
    return 'evidence_not_obtained'

def retrieval_reply(reason,requirements,language='zh'):
    radius=requirements.get('radius_km','?');interests=_interest_text(requirements.get('interests'))
    if language=='en':
        messages={
          'no_venues_in_radius':f'No catalogued venues were found within {radius} km. Try a wider radius or another hotel.',
          'no_interest_match':f'Based on the currently catalogued information, no venues matching your interests ({interests}) were found within {radius} km. Try a wider radius, another hotel or different interests.',
          'evidence_not_obtained':f'Venues were found within {radius} km, but sufficient citable cultural evidence for your interests ({interests}) was not obtained. Try a wider radius or adjust your interests.',
          'retrieval_failed':'Some retrieval services failed, timed out or did not complete. This does not establish that no suitable venues exist. Please retry.'}
    else:
        messages={
          'no_venues_in_radius':f'{radius}公里范围内没有已收录场馆，请扩大半径或更换酒店。',
          'no_interest_match':f'根据目前已收录资料，{radius}公里范围内没有匹配您兴趣（{interests}）的场馆，请扩大半径、更换酒店或调整兴趣。',
          'evidence_not_obtained':f'{radius}公里范围内有已收录场馆，但尚未取得足以支持您兴趣（{interests}）的可引用文化依据，请扩大半径或调整兴趣。',
          'retrieval_failed':'部分检索服务失败、超时或尚未完成，不能据此断言没有合适场馆，请稍后重试。'}
    return messages.get(reason,messages['evidence_not_obtained'])

def retrieve_planner_venues(venues,interests,radius_km,interest_category_ids=None):
    started=time.monotonic();deadline=started+TOTAL_WAIT
    retired=retired_ids()
    # Defensive duplicate/radius/retirement checks also protect direct callers.
    nearby={v['id']:dict(v) for v in venues if isinstance(v,dict) and v.get('status')==1 and v.get('id') not in retired and isinstance(v.get('distance_km'),(int,float)) and 0<=v['distance_km']<=radius_km}
    if not nearby:return {'result_code':'no_venues_in_radius','candidates':[],'citations':[],'venue_retrieval':[],'retrieval_diagnostics':{'reason':'no_venues_in_radius','nearby_count':0,'json_checked_count':0,'json_direct_venue_count':0,'web_selected_count':0,'web_unqueried_count':0,'semantic_status':'not_run','message':'当前半径内没有有效场馆，可扩大半径或更换酒店。'}}
    records,taxonomy,documents=_metadata()
    category_ids=normalize_category_ids(interest_category_ids) or inferred_categories(interests)
    alternatives=nearby_categories(nearby,records,taxonomy)
    eligible={id for id in nearby if not category_ids or records.get(id,{}).get('status')=='verified' and set(category_ids).intersection(records[id].get('category_ids',[]))}
    specific=_specific_question(interests,category_ids)
    if not eligible:
        reason='no_interest_match' if all(records.get(id,{}).get('status')=='verified' for id in nearby) else 'evidence_not_obtained'
        return dict(result_code=reason,candidates=[],citations=[],venue_retrieval=[],interest_alternatives=alternatives,retrieval_diagnostics=dict(reason=reason,nearby_count=len(nearby),json_checked_count=len(nearby),web_selected_count=0,semantic_status='not_run',message=retrieval_reply(reason,dict(radius_km=radius_km,interests=interests))))
    question=_interest_text(interests)
    local=_submit(_LOCAL_POOL,_LOCAL_SLOTS,retrieve,question,None,100,'venue_culture')
    local_docs=[];local_status='busy' if local is None else 'pending'
    if local is not None:
        wait([local],timeout=min(LOCAL_HEAD_START,max(0,deadline-time.monotonic())))
        if local.done():
            try:local_docs=local.result();local_docs=local_docs if isinstance(local_docs,list) else [];local_status='ok' if local_docs else 'empty'
            except Exception:local_status='unavailable'
    # Scan every in-range identity against the exact-ID JSON collection before
    # limiting expensive web work. Nearby undocumented entries must not displace
    # directly documented venues when Chroma is empty, cold or unavailable.
    json_direct={id:[item for raw in documents if raw.get('kind')=='venue_culture' and (item:=_direct(raw,venue,'local'))] for id,venue in nearby.items()}
    semantic=[]
    for raw in local_docs:
        id=raw.get('venue_id') if isinstance(raw,dict) else None
        if id in nearby and _direct(raw,nearby[id],'local') and id not in semantic:semantic.append(id)
    scored={id:_score(venue,specific or question,records,taxonomy,documents) for id,venue in nearby.items()}
    ranked=sorted(eligible,key=lambda id:(-scored[id][0],nearby[id]['distance_km'],id))
    semantic_priority=[id for id in semantic if id in eligible and (not specific or scored[id][0]>0)]
    priority=semantic_priority+[id for id in ranked if scored[id][0]>0 and id not in semantic_priority]
    documented=[id for id in ranked if json_direct[id] and id not in priority]
    rest=[id for id in ranked if id not in priority and id not in documented]
    selected=(priority+documented+rest)[:SHORTLIST_LIMIT]
    # Preserve explicit cultural matches, including web-only candidates, while
    # reserving one proven fallback if all chosen matches lack direct material.
    web={id:_submit(_WEB_POOL,_WEB_SLOTS,retrieve_web,dict(nearby[id]),question) for id in selected}
    pending=[future for future in [local,*web.values()] if future is not None and not future.done()]
    if pending:wait(pending,timeout=max(0,deadline-time.monotonic()))
    if local is not None and local.done():
        try:local_docs=local.result();local_docs=local_docs if isinstance(local_docs,list) else [];local_status='ok' if local_docs else 'empty'
        except Exception:local_docs=[];local_status='unavailable'
    elif local is not None:local_status='timeout'
    candidates=[];citations=[];statuses=[];owners={}
    for id in selected:
        venue=nearby[id];future=web[id]
        status={'id':id,'local':local_status,'web':'busy' if future is None else 'timeout','searched':False,'selection':'local_semantic' if id in semantic else 'exact_json_evidence' if json_direct[id] else 'verified_metadata_and_distance' if scored[id][0] else 'distance','matched_interests':scored[id][1],'distance_km':round(venue['distance_km'],3)}
        local_direct=[item for raw in local_docs if (item:=_direct(raw,venue,'local'))]
        # Exact-ID JSON material works even when Chroma/embedding is cold or down.
        local_direct.extend(json_direct[id])
        status['local']='ok' if local_direct else local_status if local_status in ('timeout','busy','unavailable') else 'empty'
        web_direct=[]
        if future is not None and future.done():
            try:
                response=future.result();status.update(web=response.get('status','unavailable'),searched=bool(response.get('searched')))
                web_direct=[item for raw in response.get('evidence',[]) if (item:=_direct(raw,venue,'web'))]
            except Exception:status['web']='unavailable'
        direct=[];seen=set()
        local_direct.sort(key=lambda item:(not item.get('provenance',{}).get('user_supplied_corpus'),item['id']))
        for raw in local_direct[:3]+web_direct[:3]:
            if raw['id'] not in seen:direct.append(raw);seen.add(raw['id'])
        if not direct:
            statuses.append({**status,'evidence_count':0});continue
        match_score=_score(venue,specific,records,taxonomy,[*documents,*direct])[0] if specific else 1
        if not match_score:
            statuses.append({**status,'evidence_count':len(direct),'interest_match':False});continue
        context=[]
        try:
            for raw in _guide_project_context(venue)[:2]:
                if raw.get('related_venue_id')==id and raw.get('association_basis')=='verified_classification_project_code' and all(raw.get(k) for k in ('id','title','url','text')):
                    context.append({**raw,'id':raw['id']+'-FOR-'+id,'source_id':raw['id'],'venue_id':id,'source_type':'local','scope':'general_project_background','text':raw['text'][:1800]})
        except Exception:pass
        evidence=[]
        for raw in direct+context:
            original=raw['id']
            if original in owners and owners[original]!=id:raw={**raw,'id':original+'-FOR-'+id,'source_id':original}
            owners[raw['id']]=id;evidence.append(raw)
        status['evidence_count']=len(evidence);statuses.append(status)
        candidates.append({'id':id,'name':venue['name'],'address':venue.get('address',''),'distance_km':round(venue['distance_km'],2),'knowledge':evidence})
        citations.extend({key:value for key,value in item.items() if key not in ('distance',)} for item in evidence)
    for status in statuses:
        status.update(wait_budget_seconds=TOTAL_WAIT,local_head_start_seconds=LOCAL_HEAD_START,elapsed_seconds=round(time.monotonic()-started,3))
    failed=local_status in ('busy','timeout','unavailable') or any(row['web'] in ('busy','timeout','unavailable','error') for row in statuses)
    reason='evidence_available' if candidates else empty_result_reason(nearby,records,scored,local_status,statuses,selected)
    if not candidates and specific and not any(scored[id][0] for id in eligible) and all(records.get(id,{}).get('status')=='verified' for id in nearby) and not failed:
        reason='no_interest_match'
    message=('已取得可引用场馆资料。' if candidates else '本轮检索未取得可引用场馆资料，部分检索失败或超时，可重试。' if failed else '本轮检索未取得可引用场馆资料，可调整兴趣、扩大半径或重试。')
    if not candidates:message=retrieval_reply(reason,{'radius_km':radius_km,'interests':interests})
    if len(nearby)>len(selected):message+=f'已检查范围内{len(nearby)}个场馆的本地直接资料；联网仅核查所选{len(selected)}个，其余尚未联网核查。'
    diagnostics={'reason':reason,'nearby_count':len(nearby),'json_checked_count':len(nearby),'json_direct_venue_count':sum(bool(rows) for rows in json_direct.values()),'web_selected_count':len(selected),'web_unqueried_count':len(nearby)-len(selected),'semantic_status':local_status,'message':message}
    return {'result_code':reason,'candidates':candidates,'citations':citations,'venue_retrieval':statuses,'retrieval_diagnostics':diagnostics,'interest_alternatives':alternatives}
