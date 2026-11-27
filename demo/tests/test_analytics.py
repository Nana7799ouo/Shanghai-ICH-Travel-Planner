import csv
import os
import sqlite3
import sys
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

DEMO = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(DEMO / 'backend'), str(DEMO / 'scripts')]

from app.analytics import now_ms
from app.ai.planner import PlanningSession
from app.database import Base, get_db
from app.main import app
from export_analytics import export


class AnalyticsTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / 'analytics.sqlite3'
        self.env = self.enterContext(patch.dict(os.environ, {
            'ENT205_ANALYTICS_DB': str(self.path),
            'ENT205_ANALYTICS_ENABLED': '1',
            'ENT205_ANALYTICS_TEST_MODE': '0',
            'ENT205_ANALYTICS_TEST_USER_IDS': '',
        }))
        engine = create_engine('sqlite://', poolclass=StaticPool, connect_args={'check_same_thread': False})
        self.addCleanup(engine.dispose)
        Base.metadata.create_all(engine)
        self.sessions = sessionmaker(engine, expire_on_commit=False)

        def db():
            with self.sessions() as session:
                yield session

        self.enterContext(patch.dict(app.dependency_overrides, {get_db: db}))
        self.client = TestClient(app)
        self.addCleanup(self.client.close)
        self.visitor, self.visit, self.operation = (str(uuid4()) for _ in range(3))
        self.headers = {
            'X-Analytics-Visitor': self.visitor,
            'X-Analytics-Visit': self.visit,
            'X-Analytics-Operation': self.operation,
            'X-Analytics-Request': str(uuid4()),
        }
        self.account = {'username': 'analytics_qa', 'password': 'OnlyForThisTest1'}

    def event(self, name, page):
        return {
            'event_id': str(uuid4()), 'visitor_id': self.visitor, 'visit_id': self.visit,
            'operation_id': self.operation, 'occurred_ms': now_ms(), 'name': name, 'page': page,
            'device': 'mobile', 'language': 'zh',
        }

    def collect(self, event, headers=None):
        return self.client.post('/api/analytics/events', json={'events': [event]}, headers=headers)

    def register(self):
        return self.client.post('/api/auth/register', json={
            **self.account, 'name': 'QA', 'phone': '13800000000',
        }, headers=self.headers)

    def login(self):
        return self.client.post('/api/auth/login', json=self.account, headers={
            **self.headers, 'X-Analytics-Request': str(uuid4()),
        })

    def test_anonymous_to_signed_in_funnel_and_deduplication(self):
        click = self.event('landing_cta_clicked', 'landing')
        self.assertEqual(self.collect(click).status_code, 204)
        self.assertEqual(self.collect(click).status_code, 204)
        self.assertEqual(self.register().status_code, 200)
        login = self.login()
        self.assertEqual(login.status_code, 200)
        auth = {'Authorization': 'Bearer ' + login.json()['data']['token']}
        self.assertEqual(self.collect(self.event('page_view', 'planner'), auth).status_code, 204)
        with closing(sqlite3.connect(self.path)) as db:
            rows = db.execute('SELECT name, source, visit_id, account_id FROM events ORDER BY rowid').fetchall()
        account_id = login.json()['data']['user']['id']
        self.assertEqual(rows, [
            ('landing_cta_clicked', 'client', self.visit, None),
            ('register_succeeded', 'server', self.visit, account_id),
            ('login_succeeded', 'server', self.visit, account_id),
            ('page_view', 'client', self.visit, account_id),
        ])

    def test_ingest_rejects_private_payload_and_forged_server_events(self):
        self.assertEqual(self.collect({**self.event('page_view', 'landing'), 'password': 'secret'}).status_code, 422)
        self.assertEqual(self.collect(self.event('login_succeeded', 'login')).status_code, 422)
        self.assertEqual(self.collect(self.event('page_view', 'planner')).status_code, 401)
        self.assertFalse(self.path.exists())

    def test_multi_day_results_share_operation_and_save_once(self):
        self.assertEqual(self.register().status_code, 200)
        login = self.login().json()['data']
        dates = ['2026-11-20', '2026-11-21']
        with self.sessions() as db:
            db.add(PlanningSession(id='test-trip', user_id=login['user']['id'], version=1, state={
                'kind': 'multi_day', 'status': 'editing',
                'days': [{'activity_date': day, 'state': None} for day in dates],
            }))
            db.commit()

        def generate(row, date, body, db):
            state = dict(row.state)
            state['days'] = [
                {**day, 'state': {'proposal': {'title': 'Fixture'}}}
                if day['activity_date'] == date else day for day in state['days']
            ]
            state['status'] = 'awaiting_confirmation' if all(day['state'] for day in state['days']) else 'partial'
            row.state = state
            row.version += 1

        def submit(row, body, db):
            row.state = {**row.state, 'status': 'submitted'}
            return SimpleNamespace(id='test-plan')

        def post(suffix, data):
            return self.client.post(f'/api/planner/trips/test-trip/{suffix}', json=data, headers={
                **self.headers, 'X-Analytics-Request': str(uuid4()),
                'Authorization': 'Bearer ' + login['token'],
            })

        with patch('app.ai.multi_day.generate', generate), patch('app.ai.multi_day.submit', submit):
            for version, day in enumerate(dates, 1):
                self.assertEqual(post(f'days/{day}/generate', {'version': version}).status_code, 200)
            for _ in range(2):
                self.assertEqual(post('confirm', {'version': 3, 'confirm': True}).status_code, 200)
        with closing(sqlite3.connect(self.path)) as db:
            rows = db.execute("SELECT name, operation_id FROM events WHERE page='planner' ORDER BY rowid").fetchall()
        self.assertEqual(rows, [(name, self.operation) for name in (
            'planner_day_generated', 'planner_day_generated', 'planner_draft_ready', 'planner_saved',
        )])

    def test_storage_failure_does_not_fail_login(self):
        self.assertEqual(self.register().status_code, 200)
        self.env['ENT205_ANALYTICS_DB'] = str(self.path.parent)
        self.assertEqual(self.login().status_code, 200)
        self.assertEqual(self.collect(self.event('page_view', 'landing')).status_code, 503)

    def test_export_excludes_prelogin_events_in_internal_visit(self):
        self.assertEqual(self.collect(self.event('page_view', 'landing')).status_code, 204)
        self.env['ENT205_ANALYTICS_TEST_MODE'] = '1'
        self.assertEqual(self.register().status_code, 200)
        output = self.path.with_suffix('.csv')
        export(self.path, output)
        with output.open(encoding='utf-8-sig', newline='') as stream:
            self.assertEqual(list(csv.DictReader(stream)), [])


if __name__ == '__main__':
    unittest.main()
