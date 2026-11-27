"""Link a saved plan to a single editable draft and keep each confirmed snapshot."""
from copy import deepcopy
from datetime import datetime, timedelta
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy import exists, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import aliased

from app.plan_time import utc_iso
from .multi_day import DAY, SHARED, configure, refresh
from .planner import Plan, PlanRevision, PlanningSession

LATEST_REQUIRED = '这份策划书已有更新版本，请从最新版继续修改。'


def revision_for_session(db, session_id):
    return db.scalar(select(PlanRevision).where(PlanRevision.session_id == session_id))


def saved_child_of(plan_id):
    child = aliased(Plan)
    return exists().where(PlanRevision.base_plan_id == plan_id, child.session_id == PlanRevision.session_id)


def plan_revision_info(db, plan):
    parent = revision_for_session(db, plan.session_id)
    next_revision = db.get(PlanRevision, plan.id)
    latest = not db.scalar(select(saved_child_of(plan.id))) if next_revision else True
    return dict(
        revision_number=parent.number if parent else 1,
        is_latest=latest,
        revision_draft_id=next_revision.session_id if latest and next_revision else None,
    )


def saved_versions(db, plan):
    parent = revision_for_session(db, plan.session_id)
    root_id = parent.root_plan_id if parent else plan.id
    root = db.get(Plan, root_id)
    versions = [(root, 1)]
    versions.extend(db.execute(
        select(Plan, PlanRevision.number)
        .join(PlanRevision, PlanRevision.session_id == Plan.session_id)
        .where(PlanRevision.root_plan_id == root_id, Plan.user_id == plan.user_id)
        .order_by(PlanRevision.number)
    ).all())
    latest = versions[-1][0].id
    return [
        dict(id=item.id, revision_number=number, is_latest=item.id == latest, created_at=utc_iso(item.created_at))
        for item, number in reversed(versions)
    ]


def legacy_requirements(content):
    source = content.get('requirements') or {}
    day = {key: source.get(key) for key in DAY}
    day['activity_date'] = day['activity_date'] or source.get('check_in')
    day['start_time'] = day['start_time'] or '09:00'
    if not day['return_time']:
        start = datetime.strptime(day['start_time'], '%H:%M')
        duration = source.get('duration_minutes') or 480
        day['return_time'] = min(start + timedelta(minutes=duration), start.replace(hour=23, minute=59)).strftime('%H:%M')
    day['radius_km'] = day['radius_km'] if day['radius_km'] is not None else 5
    if isinstance(day['interests'], str):
        day['interests'] = [day['interests']]
    return {**{key: source.get(key) for key in SHARED}, 'days': [day]}


def seed_revision(db, plan, link):
    content = plan.content
    trip = content.get('schema_version') == 'trip-v1'
    language = content.get('language') or 'zh'
    row = PlanningSession(id=link.session_id, user_id=plan.user_id, state={}, version=1)
    if trip:
        # The archived stay may refer to a hotel that was removed after confirmation.
        state = dict(kind='multi_day', language=language, requirements=deepcopy(content['requirements']), days=[])
        for day in content['days']:
            proposal = deepcopy(day['proposal'])
            proposal.update(status='needs_verification', user_confirmation=dict(confirmed=False, version=None))
            state['days'].append(dict(
                activity_date=day['activity_date'], version=proposal['version'],
                state=dict(status='awaiting_confirmation', requirements=proposal['requirements'], proposal=proposal,
                           preview_only=False, preview_acknowledged=True),
            ))
    else:
        configure(row, legacy_requirements(content), language, db)
        state = row.state
    state.update(
        revision=dict(base_plan_id=plan.id, base_number=link.number - 1, number=link.number),
        turns=[], document_ready=trip,
    )
    row.state = state
    refresh(row)
    return row


def existing_draft(db, plan):
    link = db.get(PlanRevision, plan.id)
    if not link:
        return None
    row = db.get(PlanningSession, link.session_id)
    if not row or row.user_id != plan.user_id or row.state.get('status') == 'submitted':
        raise HTTPException(409, LATEST_REQUIRED)
    return row


def open_revision(db, plan):
    previous = existing_draft(db, plan)
    if previous is not None:
        return previous
    parent = revision_for_session(db, plan.session_id)
    link = PlanRevision(
        base_plan_id=plan.id, root_plan_id=parent.root_plan_id if parent else plan.id,
        session_id=str(uuid4()), number=parent.number + 1 if parent else 2,
    )
    try:
        row = seed_revision(db, plan, link)
    except (KeyError, TypeError, ValueError) as error:
        raise HTTPException(422, '这份策划书缺少继续修改所需的信息。') from error
    db.add(row)
    db.flush()
    db.add(link)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        previous = existing_draft(db, plan)
        if previous is None:
            raise
        return previous
    return row


def record_turns(row, day, *entries):
    if not row.state.get('revision'):
        return
    turns = [dict(date=day, role=role, text=text) for role, text in entries if text]
    if turns:
        row.state = {**row.state, 'turns': [*row.state.get('turns', []), *turns]}
