"""Short, evidence-backed visits. Guest results are addressable by an opaque, expiring ID."""
from datetime import datetime, timedelta, timezone
from dataclasses import replace
from math import ceil
from threading import BoundedSemaphore
from typing import Literal
from uuid import NAMESPACE_URL, uuid4, uuid5
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import ForeignKey, JSON, delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Mapped, Session, mapped_column

from app.auth import get_current_user
from app.database import Base, get_db
from app.models import Hotel, Venue
from app.retirement import retired_ids
from app.venue_operations import public_information
from .bilingual import resource_display
from .itinerary_schedule import _activity_slots, MIN_VISIT, _lunch, _subtract
from .plan_a import time_window_minutes
from .planner import PlanningSession, distance, lookup_stay, lookup_weather
from .planner_retrieval import _direct, _metadata
from .planner_routing import query_points
from .venue_scheduling import clock_minutes, venue_schedule

router = APIRouter(prefix='/api/quick-trips')
BEIJING = ZoneInfo('Asia/Shanghai')
RADIUS = 5
MODE = 'public_transit'
RUN_CAPACITY = BoundedSemaphore(2)
MAX_CANDIDATES = 6
# These records describe public hands-on offerings without a verified duration or live availability.
HANDWORK_REFERENCES = {
    'SHV-C39A20C371': ('香囊手作', 'Sachet making', 0),
    'SHV-48728C1716': ('传统手作体验', 'Traditional crafts', 0),
    'SHV-84FA31C879': ('木艺手作', 'Woodcraft', 2880),
    'SHV-4ADA4DB7B6': ('土布与纺织手作', 'Textile crafts', 0),
}


class QuickRun(Base):
    __tablename__ = 'quick_trip_runs'
    id: Mapped[str] = mapped_column(primary_key=True)
    expires: Mapped[float] = mapped_column(index=True)
    content: Mapped[dict] = mapped_column(JSON)


class SavedQuickTrip(Base):
    __tablename__ = 'saved_quick_trips'
    user_id: Mapped[int] = mapped_column(ForeignKey('users.id'), primary_key=True)
    id: Mapped[str] = mapped_column(primary_key=True)
    saved_at: Mapped[float] = mapped_column()
    content: Mapped[dict] = mapped_column(JSON)


class QuickInput(BaseModel):
    hotel_id: str = Field(min_length=1, max_length=80)
    activity_date: str
    start_time: str
    return_time: str
    interest: Literal['see', 'make', 'either'] = 'either'
    adults: int = Field(ge=1, le=8, strict=True)
    language: Literal['zh', 'en'] = 'zh'
    check_in: str | None = None
    check_out: str | None = None
    preferred_venue_id: str | None = Field(default=None, max_length=80)


class QuickAdjust(BaseModel):
    action: Literal['refresh', 'replace']
    leg: int | None = Field(default=None, ge=0, le=1)
    depart_after: str | None = Field(default=None, pattern=r'^(?:[01]\d|2[0-3]):[0-5]\d$')


def ok(value):
    return {'data': value}


def clock(minute):
    return f'{minute // 60:02d}:{minute % 60:02d}'


def point(row):
    return {key: getattr(row, key) for key in ('id', 'longitude', 'latitude')}


def record(row, kind, language):
    return {**point(row), **resource_display(kind, row.id, row.name, row.address, language),
            'precision': row.precision}


def lookup_hotel(db, hotel_id):
    row = db.get(Hotel, hotel_id)
    if not row or row.status != 1:
        raise HTTPException(404, '找不到这家酒店，请重新选择。')
    return row


def checked_input(body, *, allow_started=False):
    from datetime import date
    try:
        day = date.fromisoformat(body.activity_date)
        if day.isoformat() != body.activity_date:
            raise ValueError()
        time_window_minutes(body.start_time, body.return_time)
    except ValueError:
        raise HTTPException(422, '请选择有效日期和至少 30 分钟的当天时段。') from None
    local = datetime.now(BEIJING)
    now_minute = local.hour * 60 + local.minute
    if day < local.date() or day > local.date() + timedelta(days=90) or (
        day == local.date() and now_minute >= clock_minutes(body.return_time)
    ):
        raise HTTPException(422, '请选择未来 90 天内尚未结束的时段。')
    start = clock_minutes(body.start_time)
    if not allow_started and day == local.date() and now_minute > start:
        raise HTTPException(422, '出发时间已经过去，请选择稍晚的出发时间。')
    return day, start, clock_minutes(body.return_time), (now_minute if day == local.date() else -1440 * (day - local.date()).days + now_minute)


def placement(schedule, arrive, latest_finish, interest, now_minute, minimum=MIN_VISIT):
    spans = [(max(lo, arrive), min(hi, latest_finish)) for lo, hi in schedule.windows or []
             if max(lo, arrive) < min(hi, latest_finish)]
    matching = [item for item in schedule.activities if interest=='either' or item.get('experience_type', 'see')==interest]
    slots, _, _ = _activity_slots(replace(schedule, activities=matching), spans, latest_finish - arrive, now_minute)
    if slots:
        start, end, _, activity = min(slots, key=lambda item: item[0])
        return start, end, activity
    if interest == 'make':
        return None
    for start, end in spans:
        if end - start >= minimum and schedule.can_enter(start):
            return start, min(start + 60, end), None
    return None


def result_card(venue, schedule, routing, body, start, deadline, now_minute):
    if routing['status'] != 'available':
        return None
    go = ceil(routing['legs'][0]['duration_seconds'] / 60)
    back_minutes = ceil(routing['legs'][1]['duration_seconds'] / 60) if len(routing['legs']) == 2 else 0
    lunch = _lunch(start, deadline, [schedule], now_minute)
    spans = _subtract([(start, deadline)], lunch)
    slot = next((candidate for low, high in spans if (candidate := placement(
        schedule, low + go, high - back_minutes, body.interest, now_minute))), None)
    hands_on = None
    if not slot and body.interest == 'make' and venue['id'] in HANDWORK_REFERENCES:
        zh, en, lead = HANDWORK_REFERENCES[venue['id']]
        slot = next((candidate for low, high in spans if (candidate := placement(
            replace(schedule, activities=[]), max(low + go, now_minute + lead), high - back_minutes,
            'see', now_minute, minimum=30))), None)
        if slot:
            hands_on = zh if body.language == 'zh' else en
    if not slot:
        return None
    start_at, end_at, activity = slot
    info = public_information(venue['id'], body.language, body.activity_date)
    return dict(venue=venue, routing=routing, visit_start=clock(start_at), visit_end=clock(end_at),
                depart_at=clock(start_at-go), return_at=clock(end_at+back_minutes), lunch=list(lunch) if lunch else None,
                activity=activity, hands_on=hands_on, information=info,
                visit_cost=None if hands_on else activity_cost(venue['id'], activity, info))


def activity_cost(venue_id, activity, info):
    from app.venue_operations import record_for
    if activity or not info:
        return None
    admission = (record_for(venue_id) or {}).get('admission', {})
    if admission.get('status') == 'free':
        return 0
    return admission.get('amount_cny') if admission.get('status') == 'paid' else None


def options(db, hotel, body, start, deadline, now_minute, excluded=None):
    cached = []
    retired = retired_ids()
    _, _, documents = _metadata()
    for venue in db.scalars(select(Venue).where(Venue.status == 1)):
        if venue.id in retired or venue.id == excluded or (body.preferred_venue_id and venue.id != body.preferred_venue_id):
            continue
        kilometres = distance(hotel, venue)
        if kilometres > RADIUS:
            continue
        schedule = venue_schedule(venue.id, body.activity_date, body.language)
        has_handwork = body.interest == 'make' and venue.id in HANDWORK_REFERENCES and schedule.windows
        if has_handwork or placement(schedule, start, deadline, body.interest, now_minute):
            shown = record(venue, 'venue', body.language)
            if cultural_sources(shown, documents):
                cached.append((kilometres, venue, schedule, shown))
    cards, uncertain = [], 0
    for _, venue, schedule, shown in sorted(cached, key=lambda row: (row[0], row[1].id))[:MAX_CANDIDATES]:
        routing = query_points([point(hotel), point(venue), point(hotel)], MODE)
        card = result_card(shown, schedule, routing, body, start, deadline, now_minute)
        if card:
            cards.append(card)
        if routing['status'] != 'available':
            uncertain += 1
        if len(cards) == 3:
            break
    return cards, bool(uncertain or (len(cached) > MAX_CANDIDATES and len(cards) < 3))


def save_run(db, content):
    timestamp = datetime.now(timezone.utc).timestamp()
    db.execute(delete(QuickRun).where(QuickRun.expires < timestamp))
    row = QuickRun(id=str(uuid4()), expires=timestamp + 7 * 86400, content=content)
    db.add(row)
    db.commit()
    return {'id': row.id, **content}


def run_content(db, run_id):
    row = db.get(QuickRun, run_id)
    if not row or row.expires < datetime.now(timezone.utc).timestamp():
        raise HTTPException(404, '该推荐链接已过期，请重新查找活动。')
    return row.content


def choice_at(content, index):
    if not 0 <= index < len(content['cards']):
        raise HTTPException(404, '没有这张活动卡。')
    return content['cards'][index]


@router.get('/hotel/{hotel_id}')
def quick_hotel(hotel_id: str, language: Literal['zh', 'en'] = 'zh', db: Session = Depends(get_db)):
    return ok(record(lookup_hotel(db, hotel_id), 'hotel', language))


@router.post('')
def generate(body: QuickInput, db: Session = Depends(get_db)):
    _, start, deadline, now_minute = checked_input(body)
    hotel = lookup_hotel(db, body.hotel_id)
    if not RUN_CAPACITY.acquire(blocking=False):
        raise HTTPException(429, '附近活动查询繁忙，请稍后重试。')
    try:
        cards, partial = options(db, hotel, body, start, deadline, now_minute)
        return ok(save_run(db, dict(hotel=record(hotel, 'hotel', body.language),
                                    request=body.model_dump(), cards=cards, partial=partial)))
    finally:
        RUN_CAPACITY.release()


@router.get('/runs/{run_id}')
def get_run(run_id: str, db: Session = Depends(get_db)):
    return ok({'id': run_id, **run_content(db, run_id)})


@router.post('/runs/{run_id}/{index}/adjust')
def adjust(run_id: str, index: int, change: QuickAdjust, db: Session = Depends(get_db)):
    content = run_content(db, run_id)
    original = choice_at(content, index)
    body = QuickInput.model_validate(content['request'])
    _, start, deadline, now_minute = checked_input(body, allow_started=True)
    if change.depart_after:
        start = max(start, clock_minutes(change.depart_after))
    if change.action == 'replace':
        start = max(start, now_minute)
    hotel = lookup_hotel(db, body.hotel_id)
    venue = db.get(Venue, original['venue']['id'])
    if not RUN_CAPACITY.acquire(blocking=False):
        raise HTTPException(429, '附近活动查询繁忙，请稍后重试。')
    try:
        if change.action == 'replace':
            body = body.model_copy(update={'preferred_venue_id': None})
            cards, partial = options(db, hotel, body, start, deadline, now_minute, excluded=original['venue']['id'])
        elif not venue or venue.status != 1:
            cards, partial = [], True
        else:
            from .trip_adjustments import refresh_legs
            chain = [point(hotel), point(venue), point(hotel)]
            first = 1 if now_minute >= clock_minutes(original['visit_start']) else 0
            routing, comparisons = refresh_legs(chain, MODE, original['routing'], change.leg, first=first)
            first, last = routing['legs']
            arrives = max(start, clock_minutes(original.get('depart_at', body.start_time))) + ceil(first['duration_seconds'] / 60) if first['duration_seconds'] is not None else None
            returns = clock_minutes(original['visit_end']) + ceil(last['duration_seconds'] / 60) if last['duration_seconds'] is not None else None
            card = None
            cutoff = original.get('lunch')
            if cutoff and clock_minutes(original['visit_start']) < cutoff[0]:
                deadline = min(deadline, cutoff[0])
            if arrives is not None and returns is not None and arrives <= clock_minutes(original['visit_start']) and returns <= deadline:
                card = {**original, 'routing': routing, 'return_at': clock(returns)}
            cards = [card] if card and any(item['updated'] for item in comparisons) else []
            output = save_run(db, {**content, 'saved_id': None, 'cards': cards, 'partial': any(not item['updated'] for item in comparisons)})
            return ok({**output, 'comparisons': comparisons, 'conflict': not card and bool(comparisons)})
        return ok(save_run(db, {**content, 'saved_id': None, 'request': {**body.model_dump(), 'start_time': clock(start)},
                                'cards': cards, 'partial': partial}))
    finally:
        RUN_CAPACITY.release()


@router.get('/saved')
def saved(db: Session = Depends(get_db), user=Depends(get_current_user)):
    rows = db.scalars(select(SavedQuickTrip).where(SavedQuickTrip.user_id == user.id)
                      .order_by(SavedQuickTrip.saved_at.desc())).all()
    return ok([{'id': row.id, **row.content} for row in rows])


@router.put('/saved/{run_id}/{index}')
def save(run_id: str, index: int, db: Session = Depends(get_db), user=Depends(get_current_user)):
    identity = f'{run_id}-{index}'
    row = db.get(SavedQuickTrip, (user.id, identity))
    if not row:
        content = run_content(db, run_id)
        card = choice_at(content, index)
        db.add(SavedQuickTrip(user_id=user.id, id=identity, saved_at=datetime.now(timezone.utc).timestamp(),
                              content={'hotel': content['hotel'], 'request': content['request'], 'card': card}))
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            if not db.get(SavedQuickTrip, (user.id, identity)):
                raise
    return ok({'id': identity})


@router.delete('/saved/{saved_id}')
def remove(saved_id: str, db: Session = Depends(get_db), user=Depends(get_current_user)):
    row = db.get(SavedQuickTrip, (user.id, saved_id))
    if row:
        db.delete(row)
        db.commit()
    return ok(True)


@router.post('/saved/{saved_id}/open')
def open_saved(saved_id: str, db: Session = Depends(get_db), user=Depends(get_current_user)):
    row = db.get(SavedQuickTrip, (user.id, saved_id))
    if not row:
        raise HTTPException(404, '没有这张已保存的活动卡。')
    return ok(save_run(db, {'hotel': row.content['hotel'], 'request': row.content['request'], 'saved_id': saved_id,
                            'cards': [row.content['card']], 'partial': False}))


def cultural_sources(venue, documents=None):
    if documents is None:
        _, _, documents = _metadata()
    return [source for raw in documents if raw.get('venue_id') == venue['id']
            and raw.get('kind') == 'venue_culture' and (source := _direct(raw, venue, 'local'))][:3]


def appointment_evidence(venue_id, activity):
    return dict(id=activity['id'], venue_id=venue_id, source_type='web', scope='current_service',
                title=activity['name'], url=activity['source_url'], text=activity['booking_note'],
                provenance={key:activity[key] for key in ('windows','latest_entry','duration_minutes')})


def quick_snapshot(card, requirements, language, knowledge):
    from .trip_adjustments import timed_row
    original = clock_minutes(requirements['start_time'])
    visit_start = clock_minutes(card['visit_start'])
    end = clock_minutes(card['visit_end'])
    venue_id, hotel_id = card['venue']['id'], requirements['hotel_id']
    outward, *return_legs = card['routing']['legs']
    outward_minutes = ceil(outward['duration_seconds'] / 60)
    departure = clock_minutes(card.get('depart_at', requirements['start_time']))
    back_minutes = ceil(return_legs[0]['duration_seconds'] / 60) if return_legs else 0
    returned = end + back_minutes
    buffer_label = '预留时间' if language == 'zh' else 'Buffer'
    lunch_label = '午餐与休整' if language == 'zh' else 'Lunch and rest'
    lunch = card.get('lunch')
    rows = []
    if lunch and original <= lunch[0] < lunch[1] <= departure:
        if original < lunch[0]:
            rows.append(timed_row('buffer', buffer_label, hotel_id, hotel_id, lunch[0]-original))
        rows.append(timed_row('break', lunch_label, hotel_id, hotel_id, lunch[1]-lunch[0]))
        original = lunch[1]
    if original < departure:
        rows.append(timed_row('buffer', buffer_label, hotel_id, hotel_id, departure-original))
    rows.append(timed_row('travel', '交通路线' if language == 'zh' else 'Travel route', hotel_id, venue_id,
                          outward_minutes, ['ROUTE-1'], 'route_queried'))
    if visit_start - departure > outward_minutes:
        rows.append(timed_row('buffer', '预留时间' if language == 'zh' else 'Buffer', venue_id, venue_id,
                              visit_start - departure - outward_minutes))
    activity = card['activity']
    evidence = []
    if activity:
        source = appointment_evidence(venue_id, activity)
        evidence.append(source)
        rows.append(timed_row('activity', source['title'], venue_id, venue_id, end - visit_start, [source['id']],
                              booking_note=source['text']))
    else:
        rows.append(timed_row('visit', card['venue']['name'], venue_id, venue_id, end - visit_start,
                              [item['id'] for item in knowledge]))
    if return_legs:
        rows.append(timed_row('return', '返回酒店' if language == 'zh' else 'Return to hotel', venue_id, hotel_id,
                              back_minutes, ['ROUTE-2'], 'route_queried'))
    if lunch and returned <= lunch[0] and lunch[1] <= clock_minutes(requirements['return_time']):
        location = hotel_id if return_legs else venue_id
        if returned < lunch[0]:
            rows.append(timed_row('buffer', buffer_label, location, location, lunch[0]-returned))
        rows.append(timed_row('break', lunch_label, location, location, lunch[1]-lunch[0]))
    from .trip_adjustments import number_rows
    return {'routing': card['routing'], 'evidence': evidence,
            'sections': {'timeline': number_rows(rows), 'departure': {'checks': []}}}


def selected_day(db, config, card, language, version):
    from .trip_adjustments import assemble
    hotel = record(lookup_hotel(db, config['hotel_id']), 'hotel', language)
    venue_row = db.get(Venue, card['venue']['id'])
    if not venue_row or venue_row.status != 1 or venue_row.id in retired_ids():
        raise HTTPException(409, '该活动场馆已停用，请换一个活动。')
    venue = record(venue_row, 'venue', language)
    venue['knowledge'] = cultural_sources(venue)
    if not venue['knowledge']:
        raise HTTPException(409, '场馆文化资料不足，可先继续使用已选的活动卡。')
    snapshot = quick_snapshot({**card, 'venue': venue}, config, language, venue['knowledge'])
    facts = dict(requirements=config, hotel=hotel, candidates=[venue], citations=venue['knowledge'],
                 price=lookup_stay(db, config), weather=lookup_weather(hotel, config), language=language,
                 routing=card['routing'], proposal_version=version, preview_only=True)
    return {**facts, 'proposal': assemble(facts, snapshot=snapshot), 'status': 'awaiting_confirmation',
            'preview_acknowledged': False}


def replan_selected_day(db, config, anchor, language, version):
    venue = db.get(Venue, anchor['venue_id'])
    hotel = lookup_hotel(db, config['hotel_id'])
    mode = config.get('travel_mode')
    body = QuickInput(**{key: config[key] for key in ('hotel_id','activity_date','start_time','return_time','adults')},
                      language=language, interest=anchor['interest'])
    _, start, finish, now = checked_input(body, allow_started=True)
    def unavailable():
        reply = ('The selected activity does not fit the current conditions. Adjust the time, travel mode, or search for another option.'
                 if language == 'en' else '选定活动与目前条件不匹配。请调整时间、交通方式，或回到轻量助手重新选择。')
        return dict(status='editing', requirements=config, proposal=None, reply=reply)
    if not venue or venue.status!=1 or not mode or mode=='unknown' or distance(hotel,venue) > config['radius_km']:
        return unavailable()
    schedule = venue_schedule(venue.id, config['activity_date'], language)
    activity_id = anchor.get('activity_id')
    if activity_id:
        schedule = replace(schedule, activities=[item for item in schedule.activities if item['id']==activity_id])
        if not schedule.activities:
            return unavailable()
    chain = [point(hotel), point(venue)]
    if config.get('end_anchor') not in ('hotel', 'last_venue'):
        return unavailable()
    if config['end_anchor'] == 'hotel':
        chain.append(point(hotel))
    routing = query_points(chain, mode)
    card = result_card(record(venue,'venue',language), schedule, routing, body, max(start, now), finish, now)
    if not card or (activity_id and not card['activity']):
        return unavailable()
    return selected_day(db, config, card, language, version)


@router.post('/runs/{run_id}/{index}/planner')
def to_planner(run_id: str, index: int, language: Literal['zh', 'en'] = 'zh',
               db: Session = Depends(get_db), user=Depends(get_current_user)):
    from .multi_day import configure, refresh
    session_id = str(uuid5(NAMESPACE_URL, f'ent205/quick-trip/{user.id}/{run_id}/{index}'))
    existing = db.get(PlanningSession, session_id)
    if existing and existing.user_id == user.id and existing.state.get('status') != 'submitted':
        return ok({'id': session_id})
    content = run_content(db, run_id)
    card = choice_at(content, index)
    body = QuickInput.model_validate(content['request'])
    day, _, _, _ = checked_input(body, allow_started=True)
    hotel = lookup_hotel(db, body.hotel_id)
    venue_row = db.get(Venue, card['venue']['id'])
    if not venue_row or venue_row.status != 1 or venue_row.id in retired_ids():
        raise HTTPException(409, '该活动场馆已停用，请换一个活动。')
    if card['activity'] and language != body.language:
        schedule = venue_schedule(venue_row.id, body.activity_date, language)
        translated = next((item for item in schedule.activities if item['id'] == card['activity']['id']), None)
        if translated:
            card = {**card, 'activity': translated}
    check_in, check_out = body.check_in, body.check_out
    if not (check_in and check_out and check_in <= body.activity_date <= check_out):
        check_in, check_out = day.isoformat(), (day + timedelta(days=1)).isoformat()
    stay = dict(hotel_id=hotel.id, check_in=check_in, check_out=check_out, adults=body.adults)
    daily = dict(activity_date=body.activity_date, start_time=body.start_time, return_time=body.return_time,
                 travel_mode=MODE, end_anchor='hotel', radius_km=RADIUS, interests=[], interest_category_ids=[])
    row = PlanningSession(id=str(uuid4()) if existing else session_id, user_id=user.id, state={}, version=1)
    configure(row, {**stay, 'days': [daily]}, language, db)
    config = {**stay, **row.state['requirements']['days'][0]}
    state = row.state
    state['quick_anchor'] = dict(hotel_id=body.hotel_id, activity_date=body.activity_date, venue_id=venue_row.id,
                                 interest=body.interest, activity_id=(card['activity'] or {}).get('id'))
    state['days'][0].update(version=1, state=selected_day(db, config, card, language, 1))
    row.state = state
    refresh(row)
    db.add(row)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        concurrent = db.get(PlanningSession, row.id)
        if not concurrent or concurrent.user_id != user.id:
            raise
    return ok({'id': row.id})
