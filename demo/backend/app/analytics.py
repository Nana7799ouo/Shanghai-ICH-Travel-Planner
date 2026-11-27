"""First-party usage events stored separately from product data."""
import logging
import os
import sqlite3
import time
from contextlib import closing
from pathlib import Path
from typing import Annotated, Literal
from uuid import UUID, NAMESPACE_URL, uuid5

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from .auth import get_current_user, security
from .database import DEMO_ROOT, get_db

router = APIRouter()
logger = logging.getLogger(__name__)
DEFAULT_PATH = DEMO_ROOT / 'data/database/analytics.sqlite3'
PAGES = frozenset({
    'landing', 'login', 'planner', 'guide', 'hotels', 'venues', 'plans', 'profile',
    'admin_hotels', 'admin_venues', 'admin_plans', 'admin_users',
})
CLIENT_EVENTS = {
    'page_view': PAGES,
    'landing_cta_exposed': {'landing'},
    'landing_cta_clicked': {'landing'},
    'landing_theme_selected': {'landing'},
    'auth_mode_changed': {'login'},
    'auth_submitted': {'login'},
    'auth_client_result': {'login'},
    'planner_generate_clicked': {'planner'},
    'planner_client_result': {'planner'},
    'planner_draft_shown': {'planner'},
    'planner_confirm_clicked': {'planner'},
    'planner_confirm_failed': {'planner'},
    'catalogue_filtered': {'hotels', 'venues'},
    'catalogue_filter_result': {'hotels', 'venues'},
    'hotel_map_opened': {'hotels'},
    'hotel_price_opened': {'hotels'},
    'hotel_price_result': {'hotels'},
    'venue_guide_clicked': {'venues'},
    'guide_requested': {'guide'},
    'guide_result': {'guide'},
    'plan_detail_opened': {'plans'},
}
Outcome = Literal[
    'login', 'register', 'validation', 'rejected', 'timeout', 'network', 'error',
    'ready', 'partial', 'no_results', 'results', 'answered', 'needs_selection',
    'insufficient_evidence', 'interrupted', 'unavailable',
]


class Event(BaseModel):
    model_config = ConfigDict(extra='forbid')
    event_id: UUID
    visitor_id: UUID
    visit_id: UUID
    operation_id: UUID | None = None
    occurred_ms: Annotated[int, Field(strict=True, ge=0)]
    name: Annotated[str, Field(max_length=40)]
    page: Annotated[str, Field(max_length=24)]
    outcome: Outcome | None = None
    target: Literal['planner', 'guide', 'hotels', 'venues', 'plans', 'profile', 'other'] | None = None
    device: Literal['mobile', 'desktop']
    language: Literal['zh', 'en']
    duration_ms: Annotated[int, Field(strict=True, ge=0, le=3_600_000)] | None = None


class EventBatch(BaseModel):
    model_config = ConfigDict(extra='forbid')
    events: Annotated[list[Event], Field(min_length=1, max_length=20)]


def enabled():
    return os.getenv('ENT205_ANALYTICS_ENABLED', '1') == '1'


def database_path():
    return Path(os.getenv('ENT205_ANALYTICS_DB', str(DEFAULT_PATH)))


def now_ms():
    return time.time_ns() // 1_000_000


def traffic_for(user):
    if os.getenv('ENT205_ANALYTICS_TEST_MODE') == '1':
        return 'internal'
    test_ids = os.getenv('ENT205_ANALYTICS_TEST_USER_IDS', '').split(',')
    if user and (user.role == 'admin' or str(user.id) in {item.strip() for item in test_ids}):
        return 'internal'
    return 'user' if user else 'anonymous'


def write_events(rows):
    path = database_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(path, timeout=1)) as db, db:
        db.execute('''
            CREATE TABLE IF NOT EXISTS events (
                event_id TEXT PRIMARY KEY,
                occurred_ms INTEGER NOT NULL,
                received_ms INTEGER NOT NULL,
                source TEXT NOT NULL,
                name TEXT NOT NULL,
                page TEXT NOT NULL,
                visitor_id TEXT NOT NULL,
                visit_id TEXT NOT NULL,
                operation_id TEXT,
                account_id INTEGER,
                traffic TEXT NOT NULL,
                device TEXT NOT NULL,
                language TEXT NOT NULL,
                outcome TEXT,
                target TEXT,
                duration_ms INTEGER
            )
        ''')
        db.execute('CREATE INDEX IF NOT EXISTS events_visit ON events(visit_id, occurred_ms)')
        db.execute('CREATE INDEX IF NOT EXISTS events_account ON events(account_id, occurred_ms)')
        db.executemany('''
            INSERT INTO events VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(event_id) DO NOTHING
        ''', rows)


@router.post('/api/analytics/events', status_code=204)
async def collect(request: Request, db: Session = Depends(get_db)):
    if not enabled():
        return Response(status_code=204)
    if request.headers.get('sec-fetch-site') == 'cross-site':
        raise HTTPException(403, 'Cross-site events are not accepted')
    payload = bytearray()
    async for chunk in request.stream():
        payload.extend(chunk)
        if len(payload) > 24_000:
            raise HTTPException(413, 'Event batch is too large')
    try:
        batch = EventBatch.model_validate_json(payload)
    except ValidationError:
        raise HTTPException(422, 'Invalid event batch') from None
    if any(event.page not in CLIENT_EVENTS.get(event.name, ()) for event in batch.events):
        raise HTTPException(422, 'Unknown event or page')
    credentials = await security(request)
    if request.headers.get('authorization') and credentials is None:
        raise HTTPException(401, 'Invalid session')
    if credentials is None and any(event.page not in {'landing', 'login'} for event in batch.events):
        raise HTTPException(401, 'A session is required for this event')
    received = now_ms()

    def save():
        # The account is always derived from the bearer token, never the payload.
        try:
            user = get_current_user(credentials, db) if credentials else None
        except HTTPException as error:
            if error.status_code != 401:
                raise
            user = None
        traffic = traffic_for(user)
        rows = []
        for event in batch.events:
            if user is None and event.page not in {'landing', 'login'}:
                continue
            stamp = event.occurred_ms
            if not received - 86_400_000 <= stamp <= received + 60_000:
                stamp = received
            rows.append((
                str(event.event_id), stamp, received, 'client', event.name, event.page,
                str(event.visitor_id), str(event.visit_id),
                str(event.operation_id) if event.operation_id else None,
                user.id if user else None, traffic, event.device, event.language,
                event.outcome, event.target, event.duration_ms,
            ))
        if rows:
            write_events(rows)

    try:
        await run_in_threadpool(save)
    except (sqlite3.Error, OSError):
        logger.warning('Could not write browser analytics events')
        raise HTTPException(503, 'Event storage unavailable') from None
    return Response(status_code=204)


class AnalyticsContext:
    def __init__(self, background, visitor, visit, operation, request_id, device, language):
        self.background = background
        self.visitor = visitor
        self.visit = visit
        self.operation = operation
        self.request_id = request_id
        self.device = device
        self.language = language

    def record(self, name, page, *, user=None, outcome=None, duration_ms=None):
        stamp = now_ms()
        event_id = uuid5(NAMESPACE_URL, f'ent205:{self.request_id}:{name}')
        row = (
            str(event_id), stamp, stamp, 'server', name, page, self.visitor,
            self.visit, self.operation, user.id if user else None, traffic_for(user),
            self.device, self.language, outcome, None, duration_ms,
        )
        self.background.add_task(save_server_event, row)


def save_server_event(row):
    try:
        write_events([row])
    except (sqlite3.Error, OSError):
        logger.warning('Could not write server analytics event')


def analytics_context(request: Request, background: BackgroundTasks):
    if not enabled():
        return None
    try:
        visitor, visit, operation, request_id = (
            str(UUID(request.headers[key]))
            for key in ('x-analytics-visitor', 'x-analytics-visit', 'x-analytics-operation', 'x-analytics-request')
        )
    except (KeyError, ValueError):
        return None
    device = 'mobile' if request.headers.get('x-analytics-device') == 'mobile' else 'desktop'
    language = 'en' if request.headers.get('x-analytics-language') == 'en' else 'zh'
    return AnalyticsContext(background, visitor, visit, operation, request_id, device, language)


Analytics = Annotated[AnalyticsContext | None, Depends(analytics_context)]
