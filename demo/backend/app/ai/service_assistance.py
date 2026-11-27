"""Guest requests and staff replies for a confirmed plan version."""
from datetime import datetime, timezone
from typing import Annotated, Literal
from urllib.parse import urlsplit
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field, StringConstraints
from sqlalchemy import Boolean, ForeignKey, Integer, JSON, String, UniqueConstraint, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Mapped, Session, mapped_column
from sqlalchemy.orm.exc import StaleDataError

from app.auth import get_current_user, require_admin
from app.database import Base, get_db
from app.models import User, Venue
from app.venue_operations import public_information
from .planner import Plan

router = APIRouter()
Goal = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1200)]
ReplyText = Annotated[str, StringConstraints(strip_whitespace=True, max_length=600)]


class ServiceRequest(Base):
    __tablename__ = 'plan_service_requests'
    __table_args__ = (UniqueConstraint('plan_id', 'venue_id'),)

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    plan_id: Mapped[str] = mapped_column(ForeignKey('plans.id', ondelete='CASCADE'), index=True)
    venue_id: Mapped[str] = mapped_column(String(80))
    request: Mapped[dict] = mapped_column(JSON)
    result: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    processed: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[str] = mapped_column(String(40))
    checked_at: Mapped[str | None] = mapped_column(String(40), nullable=True)
    version: Mapped[int] = mapped_column(Integer, default=1)
    __mapper_args__ = {'version_id_col': version}


class RequestItem(BaseModel):
    venue_id: Annotated[str, StringConstraints(min_length=1, max_length=80)]
    project: Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)] = ''
    kind: Literal['booking', 'information']
    goal: Goal


class NewRequests(BaseModel):
    items: list[RequestItem] = Field(min_length=1, max_length=100)


class StaffResult(BaseModel):
    verification: Literal['verified', 'partial', 'unverified']
    booked_by: Literal['self', 'hotel', 'not_required', 'unknown']
    channel: Literal['online', 'onsite', 'both', 'unknown']
    price: ReplyText = ''
    activity_time: ReplyText = ''
    entry_exit: ReplyText = ''
    notes: ReplyText = ''


class StaffUpdate(BaseModel):
    version: int = Field(ge=1)
    processed: bool
    result: StaffResult | None = None


def now():
    return datetime.now(timezone.utc).isoformat()


def ok(data):
    return dict(code=200, message='success', data=data)


def confirmed_plan(db, plan_id, user):
    plan = db.get(Plan, plan_id)
    if not plan or plan.user_id != user.id:
        raise HTTPException(404, '策划书不存在')
    if plan.content.get('status') != 'submitted' and not plan.content.get('user_confirmation', {}).get('confirmed'):
        raise HTTPException(409, '请先确认保存策划书。')
    return plan


def plan_venues(plan):
    """Take venue identities and dates from the saved version, never from form text."""
    content = plan.content
    if content.get('schema_version') == 'trip-v1':
        days = [(day.get('activity_date'), day.get('proposal') or {}) for day in content.get('days', [])]
    else:
        days = [(content.get('requirements', {}).get('activity_date'), content)]
    venues = {}
    for activity_date, proposal in days:
        sections = proposal.get('sections') or {}
        activity_date = activity_date or (sections.get('trip_conditions') or {}).get('date')
        sources = {source['id']: source for source in proposal.get('evidence', [])
                   if source.get('id') and source.get('scope') == 'current_service'
                   and source.get('visibility') != 'internal'
                   and (source.get('provenance') or {}).get('visibility') != 'internal'}
        cards = sections.get('stop_cards') or proposal.get('venues') or []
        for card in cards:
            venue_id = card.get('venue_id') or card.get('id')
            if not isinstance(venue_id, str) or not card.get('name'):
                continue
            venue = venues.setdefault(venue_id, dict(
                id=venue_id, name=card['name'], address=card.get('address'), dates=[], projects=[], project_links={},
            ))
            if activity_date and activity_date not in venue['dates']:
                venue['dates'].append(activity_date)
            for row in sections.get('timeline', []):
                label = row.get('label')
                if row.get('type') != 'activity' or row.get('to_id') != venue_id or not label:
                    continue
                venue['projects'].append(label)
                venue['project_links'].setdefault(label, []).extend(
                    contact_links((source['title'], source.get('url')) for source in
                                  (sources.get(id) for id in row.get('basis_ids', []))
                                  if source and source.get('venue_id') == venue_id)
                )
    return venues


def contact_links(items):
    links = {}
    for label, url in items:
        try:
            parsed = urlsplit(url)
        except (TypeError, ValueError):
            continue
        if parsed.scheme in ('https', 'http') and parsed.hostname and not parsed.username:
            links.setdefault(url, dict(label=label, url=url))
    return list(links.values())


def resources(db, plan):
    venues = plan_venues(plan)
    records = {row.id: row for row in db.scalars(select(Venue).where(Venue.id.in_(venues)))}
    language = plan.content.get('language', 'zh')
    lang = int(language == 'en')
    for venue in venues.values():
        info = public_information(venue['id'], language) or {}
        projects = info.get('projects', [])
        venue['projects'] = list(dict.fromkeys(venue['projects'] + [project['name'][lang] for project in projects]))
        venue['self_only_projects'] = [name for project in projects if project.get('selfOnly') for name in project['name']]
        venue['reference'] = (info.get('activities') or {}).get('summary', '')
        venue['phones'] = [dict(label=phone['label'][lang], number=phone['number']) for phone in info.get('phones', [])]
        venue['wechat'] = (info.get('wechat') or {}).get('name')
        record = records.get(venue['id'])
        items = [(link['label'][lang], link['url']) for link in info.get('booking_links', [])]
        if record and record.source_url:
            items.append(('场馆资料来源', record.source_url))
        venue['links'] = contact_links(items)
        for project in projects:
            if project.get('links'):
                venue['project_links'].setdefault(project['name'][lang], []).extend(
                    contact_links((link['label'][lang], link['url']) for link in project['links'])
                )
    return venues


def request_rows(db, plan_id):
    return list(db.scalars(select(ServiceRequest).where(ServiceRequest.plan_id == plan_id).order_by(ServiceRequest.created_at, ServiceRequest.id)))


def summaries(db, plan_ids):
    if not plan_ids:
        return {}
    query = select(ServiceRequest.plan_id, ServiceRequest.processed, func.count()).where(
        ServiceRequest.plan_id.in_(plan_ids)
    ).group_by(ServiceRequest.plan_id, ServiceRequest.processed)
    counts = {}
    for plan_id, processed, count in db.execute(query):
        total = counts.setdefault(plan_id, dict(requested=0, processed=0))
        total['requested'] += count
        total['processed'] += count if processed else 0
    return counts


def serialize(row, staff=False):
    return dict(
        id=row.id, venue_id=row.venue_id, **row.request,
        processed=row.processed, created_at=row.created_at, checked_at=row.checked_at,
        result=row.result if staff or row.processed else None,
        **({'version': row.version} if staff else {}),
    )


def guest_view(db, plan, venues=None):
    if venues is None:
        venues = resources(db, plan)
    options = [
        {key: venue[key] for key in ('id', 'name', 'address', 'dates', 'projects', 'self_only_projects')}
        for venue in venues.values()
    ]
    return dict(venues=options, requests=[serialize(row) for row in request_rows(db, plan.id)])


@router.get('/api/plans/{plan_id}/assistance')
def get_assistance(plan_id: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return ok(guest_view(db, confirmed_plan(db, plan_id, user)))


@router.post('/api/plans/{plan_id}/assistance')
def request_assistance(plan_id: str, body: NewRequests, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    plan = confirmed_plan(db, plan_id, user)
    venues = resources(db, plan)
    requested = {item.venue_id for item in body.items}
    if len(requested) != len(body.items) or not requested <= venues.keys():
        raise HTTPException(422, '请选择这版策划书中的场馆，每个场馆提交一条需求。')
    pending = []
    for item in body.items:
        venue = venues[item.venue_id]
        if item.project and item.project not in venue['projects']:
            raise HTTPException(422, '所选活动已变更，请刷新后重试。')
        # An unspecified project may include any of the venue's self-booked activities.
        self_only = bool(venue['self_only_projects']) and (
            not item.project or item.project in venue['self_only_projects']
            or any(name in item.goal for name in venue['self_only_projects'])
        )
        snapshot = dict(
            venue_name=venue['name'], address=venue['address'], dates=venue['dates'],
            project=item.project, kind=item.kind, goal=item.goal, self_only=self_only,
            reference=venue['reference'], phones=venue['phones'], wechat=venue['wechat'],
            links=contact_links((link['label'], link['url'])
                                for link in venue['project_links'].get(item.project, []) + venue['links']),
        )
        pending.append((item.venue_id, snapshot))
    for attempt in range(2):
        existing = {row.venue_id: row.request for row in request_rows(db, plan.id)}
        if any(venue_id in existing and any(existing[venue_id][key] != snapshot[key]
                for key in ('kind', 'project', 'goal')) for venue_id, snapshot in pending):
            raise HTTPException(409, '已提交该场馆的需求，请刷新查看。')
        db.add_all(ServiceRequest(id=str(uuid4()), plan_id=plan.id, venue_id=venue_id,
                                  request=snapshot, created_at=now())
                   for venue_id, snapshot in pending if venue_id not in existing)
        try:
            db.commit()
            break
        except IntegrityError:
            db.rollback()
            if attempt:
                raise HTTPException(409, '需求正在更新，请刷新后重试。') from None
    return ok(guest_view(db, plan, venues))


@router.get('/api/admin/service-assistance')
def staff_requests(status: Literal['all', 'pending', 'processed'] = 'all',
                   page: int = Query(1, ge=1), page_size: int = Query(12, ge=1, le=50),
                   db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    query = select(ServiceRequest, Plan, User.name).join(Plan, Plan.id == ServiceRequest.plan_id).join(User, User.id == Plan.user_id)
    if status != 'all':
        query = query.where(ServiceRequest.processed == (status == 'processed'))
    total = db.scalar(select(func.count()).select_from(query.subquery()))
    query = query.order_by(ServiceRequest.processed, ServiceRequest.created_at.desc(), ServiceRequest.id)
    rows = [
        {**serialize(row, staff=True), 'plan_title': plan.content.get('title'), 'guest_name': name}
        for row, plan, name in db.execute(query.offset((page - 1) * page_size).limit(page_size))
    ]
    return ok(dict(list=rows, total=total))


@router.patch('/api/admin/service-assistance/{request_id}')
def update_assistance(request_id: str, body: StaffUpdate, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    row = db.get(ServiceRequest, request_id)
    if not row:
        raise HTTPException(404, '客服需求不存在。')
    if row.version != body.version:
        raise HTTPException(409, '其他客服已更新，请刷新后重试。')
    if body.processed:
        result = body.result
        if not result:
            raise HTTPException(422, '处理前请填写预约清单。')
        if row.request.get('self_only') and result.booked_by == 'hotel':
            raise HTTPException(422, '该需求涉及馆方要求本人预约的项目。')
        if result.verification == 'unverified' and not result.notes:
            raise HTTPException(422, '请备注未核实的原因。')
        if not (result.price or result.activity_time or result.entry_exit or result.notes
                or result.booked_by != 'unknown' or result.channel != 'unknown'):
            raise HTTPException(422, '请至少填写一项核查结果或备注。')
        row.result = result.model_dump()
    row.processed = body.processed
    row.checked_at = now() if body.processed else None
    try:
        db.commit()
    except StaleDataError:
        db.rollback()
        raise HTTPException(409, '其他客服已更新，请刷新后重试。') from None
    return ok(serialize(row, staff=True))
