from typing import Literal
from .bilingual import alias_ids, resource_display
from uuid import uuid4
from time import monotonic
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from sqlalchemy import select
from sqlalchemy.orm.exc import StaleDataError
from sqlalchemy.exc import IntegrityError
from app.database import get_db
from app.auth import get_current_user, require_admin
from app.analytics import Analytics
from app.models import Venue,Hotel
from app.retirement import retired_ids
from app.plan_time import utc_iso,date_bounds
from .knowledge import guide
from .planner import PlanningSession, Plan, build_graph
from .plan_revisions import LATEST_REQUIRED, open_revision, plan_revision_info, record_turns, revision_for_session, saved_child_of, saved_versions
from . import knowledge_models
from .translation import translate, TranslationFailure
from .trip_adjustments import DayChangeRequest, DayChangeConfirm
from .quick_trips import router as quick_router
from .service_assistance import router as assistance_router, summaries as assistance_summaries
from fastapi.responses import StreamingResponse
from types import SimpleNamespace

router=APIRouter()
router.include_router(quick_router)
router.include_router(assistance_router)
def ok(data):return dict(code=200,message='success',data=data)
class GuideInput(BaseModel):
    language:Literal['zh','en']='zh'
    venue_name:str=Field(default='',max_length=300)
    venue_id:str|None=None
    question:str=Field(default='',max_length=2000)
class MessageInput(BaseModel):
    language:Literal['zh','en']|None=None
    message:str=Field(default='',max_length=4000)
    requirements:dict|None=None
class Confirmation(BaseModel):
    confirm:bool=False
    version:int

class TranslationInput(BaseModel):
    texts:list[str]=Field(min_length=1,max_length=50)
    target:str
    purpose:str

@router.post('/api/i18n/translate')
def translate_text(body:TranslationInput,user=Depends(get_current_user)):
    if body.target not in ('zh','en') or body.purpose not in ('input','output'):
        raise HTTPException(422,'翻译参数无效')
    if any(len(text)>4000 for text in body.texts) or sum(map(len,body.texts))>12000:
        raise HTTPException(422,'翻译文本超出长度限制')
    try:
        return ok({'texts':translate(body.texts,body.target,body.purpose),'target':body.target})
    except ValueError:
        raise HTTPException(422,'翻译文本无效')
    except TranslationFailure:
        raise HTTPException(503,'翻译服务暂不可用，请稍后重试')

@router.get('/api/hotels/{hotel_id}/weather')
def hotel_weather(hotel_id:str,activity_date:str|None=None,check_in:str|None=None,db:Session=Depends(get_db),user=Depends(get_current_user)):
    from datetime import date
    from app.weather import get_weather
    hotel=db.get(Hotel,hotel_id)
    if not hotel or hotel.status!=1:raise HTTPException(404,'Hotel not found or inactive')
    for value in (activity_date,check_in):
        if value is not None:
            try:
                if date.fromisoformat(value).isoformat()!=value:raise ValueError()
            except (ValueError,TypeError):raise HTTPException(422,'Dates must use YYYY-MM-DD')
    snapshot=get_weather(dict(id=hotel.id,name=hotel.name,address=hotel.address,latitude=hotel.latitude,longitude=hotel.longitude),dict(activity_date=activity_date,check_in=check_in))
    return ok(snapshot)

def resolve_guide_venue(body,db):
    q=db.query(Venue).filter(Venue.status==1)
    if retired_ids():q=q.filter(Venue.id.notin_(retired_ids()))
    if body.venue_id:
        from app.venue_identity import canonical_id
        v=q.filter(Venue.id==canonical_id(body.venue_id)).first()
        if not v:raise HTTPException(404,'场馆不存在')
        return v
    if not body.venue_name.strip():raise HTTPException(422,'请输入场馆名称')
    escaped=body.venue_name.strip().replace('\\','\\\\').replace('%','\\%').replace('_','\\_')
    matches=q.filter(Venue.name.ilike('%'+escaped+'%',escape='\\')).limit(30).all()
    aliases=alias_ids('venue',body.venue_name)
    if aliases:matches=list({v.id:v for v in matches+q.filter(Venue.id.in_(aliases)).all()}.values())
    exact=[v for v in matches if v.name==body.venue_name.strip()]
    if len(exact)==1:matches=exact
    if len(matches)!=1:return dict(status='needs_selection' if matches else 'insufficient_evidence',language=body.language,answer=('Please select a specific venue.' if matches else 'No matching venue found. Please check the name.') if body.language=='en' else ('请选择具体场馆。' if matches else '未找到匹配场馆，请核对名称。'),citations=[],venues=[dict(id=v.id,name=v.name,address=v.address) for v in matches])
    return matches[0]

@router.post('/api/ai/venue-guide')
def venue_guide(body:GuideInput,db:Session=Depends(get_db),user=Depends(get_current_user)):
    venue=resolve_guide_venue(body,db)
    return ok(venue if isinstance(venue,dict) else guide(venue,body.question,body.language))

@router.post('/api/ai/venue-guide/stream')
def venue_guide_stream(body:GuideInput,db:Session=Depends(get_db),user=Depends(get_current_user)):
    from .guide_stream import sse_events
    import json
    venue=resolve_guide_venue(body,db)
    if isinstance(venue,dict):
        async def selection():yield 'data: '+json.dumps(dict(type='complete',result=venue),ensure_ascii=False)+'\n\n'
        events=selection()
    else:
        snapshot=SimpleNamespace(**{key:getattr(venue,key) for key in ('id','name','address','status')})
        events=sse_events(snapshot,body.question,body.language)
    return StreamingResponse(events,media_type='text/event-stream',headers={'Cache-Control':'no-cache, no-transform','X-Accel-Buffering':'no'})

def owned(db,sid,user):
    row=db.get(PlanningSession,sid)
    if not row or row.user_id!=user.id:raise HTTPException(404,'会话不存在')
    return row
def session_out(row):
    result=dict(id=row.id,version=row.version,**row.state)
    if result.get('kind')=='multi_day':
        from .trip_discussion import review_plan
        result['days']=[{**day,'review':review_plan(day.get('state'))} for day in result['days']]
    return result
def run(row,body,db):
    if row.state.get('kind')=='multi_day':raise HTTPException(409,'Use trip day generation endpoint')
    r=dict(row.state.get('requirements',{}))
    allowed={'hotel_id','check_in','check_out','adults','interests','duration_minutes','radius_km','sop_id','activity_date','start_time','return_time','travel_mode','end_anchor','budget_cny','interest_category_ids'}
    r.update({k:v for k,v in (body.requirements or {}).items() if k in allowed})
    language=body.language or row.state.get('language','zh')
    row.state=dict(build_graph(db).invoke(dict(language=language,message=body.message,requirements=r,proposal_version=(row.version or 0)+1,explicit_requirements={k:v for k,v in (body.requirements or {}).items() if k in allowed})))
    row.state={**row.state,'language':language}
    row.version=(row.version or 0)+1
    try:db.commit()
    except StaleDataError:
        db.rollback();raise HTTPException(409,'会话已被更新，请刷新后重试')
    return ok(session_out(row))
@router.post('/api/planner/sessions')
def create(body:MessageInput,db:Session=Depends(get_db),user=Depends(get_current_user)):
    row=PlanningSession(id=str(uuid4()),user_id=user.id,state={},version=0);db.add(row)
    return run(row,body,db)
@router.get('/api/planner/sessions/{sid}')
def get(sid:str,db:Session=Depends(get_db),user=Depends(get_current_user)):
    return ok(session_out(owned(db,sid,user)))
@router.post('/api/planner/sessions/{sid}/messages')
def message(sid:str,body:MessageInput,db:Session=Depends(get_db),user=Depends(get_current_user)):
    row=owned(db,sid,user)
    if row.state.get('status')=='submitted':raise HTTPException(409,'已提交会话不能修改，请建立新会话')
    return run(row,body,db)
@router.post('/api/planner/sessions/{sid}/confirm')
def confirm(sid:str,body:Confirmation,db:Session=Depends(get_db),user=Depends(get_current_user)):
    row=owned(db,sid,user)
    if row.state.get('kind')=='multi_day':raise HTTPException(409,'Use trip confirmation endpoint')
    existing=db.query(Plan).filter(Plan.session_id==sid).first()
    if existing:return ok({**session_out(row),'plan_id':existing.id})
    if any(item.get('id') in retired_ids() or item.get('venue_id') in retired_ids() for item in row.state.get('candidates',[])):
        raise HTTPException(409,'草案包含已退役场馆，请重新生成后确认')
    if body.version!=row.version:raise HTTPException(409,'草案已更新，请重新核对')
    if not body.confirm or row.state.get('status')!='awaiting_confirmation' or not row.state.get('proposal'):raise HTTPException(409,'必须先生成完整草案并明确确认')
    row.state=dict(build_graph(db,row).invoke({**row.state,'action':'confirm','confirmed':True}));row.version+=1
    try:db.commit()
    except (StaleDataError,IntegrityError):
        db.rollback();raise HTTPException(409,'会话已提交或更新，请刷新后重试')
    return ok(session_out(row))
def plan_out(p,db=None):
    result={**p.content,'id':p.id,'user_id':p.user_id,'session_id':p.session_id,'version':p.version,'created_at':utc_iso(p.created_at)}
    if db is not None:
        result.update(plan_revision_info(db,p))
    return result
@router.get('/api/plans')
def plans(page:int=1,page_size:int=12,db:Session=Depends(get_db),user=Depends(get_current_user)):
    return listing(db.query(Plan).filter(Plan.user_id==user.id,~saved_child_of(Plan.id)),page,page_size,db=db)
def owned_plan(db,pid,user):
    p=db.get(Plan,pid)
    if not p or p.user_id!=user.id:raise HTTPException(404,'策划书不存在')
    return p
@router.get('/api/plans/{pid}')
def plan(pid:str,db:Session=Depends(get_db),user=Depends(get_current_user)):
    return ok(plan_out(owned_plan(db,pid,user),db))
@router.get('/api/plans/{pid}/versions')
def plan_versions(pid:str,db:Session=Depends(get_db),user=Depends(get_current_user)):
    return ok(saved_versions(db,owned_plan(db,pid,user)))
@router.post('/api/plans/{pid}/revision')
def revise_plan(pid:str,db:Session=Depends(get_db),user=Depends(get_current_user)):
    row=open_revision(db,owned_plan(db,pid,user))
    return ok(session_out(row))
def listing(q,page,size,db=None):
    if page<1 or not 1<=size<=100:raise HTTPException(422,'分页参数无效')
    plans=q.order_by(Plan.created_at.is_(None),Plan.created_at.desc(),Plan.id.desc()).offset((page-1)*size).limit(size).all()
    counts=assistance_summaries(db,[p.id for p in plans]) if db is not None else {}
    rows=[plan_out(p,db) for p in plans]
    for row in rows:
        row['assistance']=counts.get(row['id'],dict(requested=0,processed=0))
    return ok(dict(list=rows,total=q.count(),page=page,page_size=size))
@router.get('/api/admin/plans')
def admin_plans(page:int=1,page_size:int=12,start_date:str|None=None,end_date:str|None=None,db:Session=Depends(get_db),user=Depends(require_admin)):
    lower,upper=date_bounds(start_date,end_date)
    query=db.query(Plan)
    if lower:query=query.filter(Plan.created_at>=lower)
    if upper:query=query.filter(Plan.created_at<upper)
    return listing(query,page,page_size)


class TripUpdate(MessageInput):
    version:int
class TripGenerate(BaseModel):
    version:int
    language:Literal['zh','en']|None=None
    message:str=Field(default='',max_length=4000)
    find_followup:bool=False
    followup_venue_id:str|None=Field(default=None,min_length=1,max_length=80)
    preview_only:bool=False
    acknowledge_preview:bool=False
class TripFinalize(BaseModel):
    version:int
def trip_commit(db):
    try:db.commit()
    except (StaleDataError,IntegrityError):
        db.rollback();raise HTTPException(409,'Trip was updated; refresh before retrying')
def trip_owned(db,sid,user):
    row=owned(db,sid,user)
    if row.state.get('kind')!='multi_day':raise HTTPException(409,'Not a multi-day trip')
    return row
@router.post('/api/planner/trips')
def create_trip(body:MessageInput,db:Session=Depends(get_db),user=Depends(get_current_user)):
    from .multi_day import configure
    row=PlanningSession(id=str(uuid4()),user_id=user.id,state={},version=1)
    configure(row,body.requirements,body.language or 'zh',db);db.add(row);trip_commit(db)
    return ok(session_out(row))
@router.patch('/api/planner/trips/{sid}')
def update_trip(sid:str,body:TripUpdate,db:Session=Depends(get_db),user=Depends(get_current_user)):
    from .multi_day import configure
    row=trip_owned(db,sid,user)
    if row.version!=body.version or row.state.get('status')=='submitted':raise HTTPException(409,'Trip changed or submitted')
    configure(row,body.requirements,body.language or row.state['language'],db);row.version+=1;trip_commit(db)
    return ok(session_out(row))
@router.post('/api/planner/trips/{sid}/days/{activity_date}/generate')
def generate_trip_day(sid:str,activity_date:str,body:TripGenerate,db:Session=Depends(get_db),user=Depends(get_current_user),analytics:Analytics=None):
    from .multi_day import generate
    started=monotonic()
    row=trip_owned(db,sid,user)
    revision=bool(row.state.get('revision'))
    message=body.message.strip()
    if revision and not message:
        english=row.state['language']=='en'
        if body.acknowledge_preview:
            message='Keep this itinerary.' if english else '保留当前行程。'
        elif body.followup_venue_id:
            previous=next((item.get('state') or {} for item in row.state['days'] if item['activity_date']==activity_date),{})
            options=(previous.get('followup_search') or {}).get('options',[])
            name=next((item.get('name') for item in options if item['id']==body.followup_venue_id),None)
            if name:message=f'Add {name}.' if english else f'加入{name}。'
    generate(row,activity_date,body,db)
    day=next((item.get('state') or {} for item in row.state.get('days',[]) if item['activity_date']==activity_date),{})
    if revision:
        reply=day.get('revision_notice') or (None if day.get('followup_search') else day.get('reply'))
        record_turns(row,activity_date,('user',message),('assistant',reply))
    trip_commit(db)
    if analytics:
        reason=day.get('result_code')
        outcome='ready' if day.get('proposal') else 'partial'
        if reason in {'no_interest_match','no_venues_in_radius','evidence_not_obtained'}:
            outcome=reason
        analytics.record('planner_day_generated','planner',user=user,outcome=outcome,duration_ms=round((monotonic()-started)*1000))
        if row.state.get('status')=='awaiting_confirmation':
            analytics.record('planner_draft_ready','planner',user=user)
    return ok(session_out(row))
@router.post('/api/planner/trips/{sid}/confirm')
def confirm_trip(sid:str,body:Confirmation,db:Session=Depends(get_db),user=Depends(get_current_user),analytics:Analytics=None):
    from .multi_day import submit
    row=trip_owned(db,sid,user)
    was_submitted=row.state.get('status')=='submitted'
    if row.state.get('revision') and not was_submitted:
        revision=revision_for_session(db,sid)
        if revision is None or db.scalar(select(saved_child_of(revision.base_plan_id))):
            raise HTTPException(409,LATEST_REQUIRED)
        if row.version==1 or not row.state.get('document_ready'):
            raise HTTPException(409,'请先修改并预览新版策划书。')
    plan=submit(row,body,db)
    trip_commit(db)
    if analytics and not was_submitted:
        analytics.record('planner_saved','planner',user=user)
    return ok({**session_out(row),'plan_id':plan.id})

@router.post('/api/planner/trips/{sid}/days/{activity_date}/finalize')
def finalize_trip_day(sid:str,activity_date:str,body:TripFinalize,db:Session=Depends(get_db),user=Depends(get_current_user)):
    from .multi_day import finalize_day
    row=trip_owned(db,sid,user)
    already_ready=row.state.get('document_ready')
    finalize_day(row,activity_date,body)
    if not already_ready and row.state.get('document_ready'):
        reply='The revised plan is ready to preview and save.' if row.state['language']=='en' else '新版策划书已生成，可以查看并保存。'
        record_turns(row,activity_date,('assistant',reply))
    trip_commit(db)
    return ok(session_out(row))

@router.post('/api/planner/trips/{sid}/days/{activity_date}/adjustments')
def preview_day_change(sid: str, activity_date: str, body: DayChangeRequest,
                       db: Session = Depends(get_db), user=Depends(get_current_user)):
    from .trip_adjustments import preview
    row = trip_owned(db, sid, user)
    result = preview(db, row, activity_date, body)
    trip_commit(db)
    return ok(result)

@router.post('/api/planner/trips/{sid}/days/{activity_date}/adjustments/apply')
def apply_day_change(sid: str, activity_date: str, body: DayChangeConfirm,
                     db: Session = Depends(get_db), user=Depends(get_current_user)):
    from .trip_adjustments import apply
    row = trip_owned(db, sid, user)
    apply(db, row, activity_date, body)
    day = next(item for item in row.state['days'] if item['activity_date'] == activity_date)
    record_turns(row, activity_date, ('assistant', day['state']['reply']))
    trip_commit(db)
    return ok(session_out(row))
