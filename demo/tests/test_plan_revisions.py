"""Exercise saved-plan revisions with real SQLite and deterministic planner output."""
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch
import sys

from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'backend'))
from app.database import Base
from app.models import Hotel, User
from app.ai import multi_day
from app.ai.plan_a import build_plan_a
from app.ai.planner import Plan, PlanningSession
from app.ai.router import (
    Confirmation, MessageInput, TripFinalize, TripGenerate, TripUpdate, confirm_trip,
    create_trip, finalize_trip_day, generate_trip_day, get, plan, plans, plan_versions,
    revise_plan, update_trip,
)
from test_plan_a_contract import fixture


def proposal(requirements, version):
    _, hotel, venues, price, citations, copy = fixture()
    return build_plan_a(requirements, hotel, venues, price, citations, copy, [],
                        datetime.now(timezone.utc), version=version)


class PlanRevisionTests(TestCase):
    def setUp(self):
        self.engine = create_engine('sqlite://')
        self.addCleanup(self.engine.dispose)
        Base.metadata.create_all(self.engine)
        self.user = SimpleNamespace(id=1)
        self.other = SimpleNamespace(id=2)
        first_day = multi_day.shanghai_today() + timedelta(days=2)
        self.config = dict(
            hotel_id='SIM-H', check_in=str(first_day), check_out=str(first_day + timedelta(days=2)), adults=2,
            days=[
                dict(activity_date=str(first_day + timedelta(days=offset)), start_time='09:00', return_time='12:00',
                     travel_mode='walk', end_anchor='hotel', radius_km=5, interests=['传统技艺'])
                for offset in range(2)
            ],
        )
        with Session(self.engine) as db:
            db.add(User(id=1, username='owner', password='', name='Owner', phone='1', role='user', status=1))
            db.add(User(id=2, username='other', password='', name='Other', phone='2', role='user', status=1))
            db.add(Hotel(id='SIM-H', name='模拟酒店', address='模拟地址', longitude=121, latitude=31, status=1))
            db.commit()
            trip = create_trip(MessageInput(language='zh', requirements=self.config), db, self.user)['data']
            row = db.get(PlanningSession, trip['id'])
            self.config = deepcopy(trip['requirements'])
            updated = deepcopy(row.state)
            for entry, day in zip(updated['days'], self.config['days']):
                requirement = {**{key: self.config[key] for key in multi_day.SHARED}, **day}
                entry.update(version=1, state=dict(
                    status='awaiting_confirmation', requirements=requirement, proposal=proposal(requirement, 1),
                    preview_only=False, preview_acknowledged=True,
                ))
            row.state = updated
            multi_day.refresh(row)
            db.commit()
            saved = confirm_trip(row.id, Confirmation(confirm=True, version=row.version), db, self.user)['data']
            self.original_id = saved['plan_id']
            self.original = deepcopy(db.get(Plan, self.original_id).content)

    def test_revision_resumes_isolates_days_and_saves_history(self):
        with Session(self.engine) as db:
            draft = revise_plan(self.original_id, db, self.user)['data']
            sid = draft['id']
            self.assertTrue(draft['document_ready'])
            self.assertEqual(draft['revision']['number'], 2)
            self.assertEqual(draft['days'][0]['state']['proposal']['sections'], self.original['days'][0]['proposal']['sections'])
            with self.assertRaises(HTTPException):
                confirm_trip(sid, Confirmation(confirm=True, version=draft['version']), db, self.user)
            with self.assertRaises(HTTPException) as denied:
                revise_plan(self.original_id, db, self.other)
            self.assertEqual(denied.exception.status_code, 404)
            self.assertEqual(plans(1, 12, db, self.user)['data']['list'][0]['revision_draft_id'], sid)
        with Session(self.engine) as db:
            reopened = revise_plan(self.original_id, db, self.user)['data']
            self.assertEqual(reopened, draft)
            change = deepcopy(self.config)
            day = change['days'][1]
            day['start_time'] = '09:30'
            day_id = day['activity_date']
            updated = update_trip(sid, TripUpdate(version=draft['version'], requirements=change), db, self.user)['data']
            self.assertEqual(updated['days'][0], draft['days'][0])
            self.assertIsNone(updated['days'][1]['state'])
            with self.assertRaises(HTTPException) as stale:
                update_trip(sid, TripUpdate(version=draft['version'], requirements=change), db, self.user)
            self.assertEqual(stale.exception.status_code, 409)
            req = {**{key: change[key] for key in multi_day.SHARED}, **day}
            with patch.object(multi_day, 'build_graph') as graph:
                graph.return_value.invoke.side_effect = lambda state: dict(
                    status='awaiting_confirmation', requirements=req,
                    proposal=proposal(req, state['proposal_version']), reply='第二天改为九点半出发。',
                )
                edited = generate_trip_day(sid, day_id, TripGenerate(
                    version=updated['version'], message='第二天改为九点半出发', preview_only=True,
                ), db, self.user)['data']
            acknowledged = generate_trip_day(sid, day_id, TripGenerate(
                version=edited['version'], acknowledge_preview=True, preview_only=True,
            ), db, self.user)['data']
            with patch.object(multi_day, 'compose_proposal', side_effect=lambda state, **unused: proposal(req, state['proposal_version'])):
                preview = finalize_trip_day(sid, day_id, TripFinalize(version=acknowledged['version']), db, self.user)['data']
            self.assertTrue(preview['document_ready'])
        with Session(self.engine) as db:
            restored = get(sid, db, self.user)['data']
            self.assertEqual(restored['turns'][0], dict(date=day_id, role='user', text='第二天改为九点半出发'))
            self.assertIn('九点半', restored['turns'][1]['text'])
            self.assertEqual(restored['days'][0], draft['days'][0])
            result = confirm_trip(sid, Confirmation(confirm=True, version=restored['version']), db, self.user)['data']
            latest = result['plan_id']
            self.assertEqual(confirm_trip(sid, Confirmation(confirm=True, version=restored['version']), db, self.user)['data']['plan_id'], latest)
            self.assertEqual([row['id'] for row in plans(1, 12, db, self.user)['data']['list']], [latest])
            self.assertEqual([row['id'] for row in plan_versions(latest, db, self.user)['data']], [latest, self.original_id])
            self.assertFalse(plan(self.original_id, db, self.user)['data']['is_latest'])
            self.assertEqual(db.get(Plan, self.original_id).content, self.original)
            with self.assertRaises(HTTPException) as outdated:
                revise_plan(self.original_id, db, self.user)
            self.assertEqual(outdated.exception.status_code, 409)
            self.assertEqual(revise_plan(latest, db, self.user)['data']['revision']['number'], 3)
