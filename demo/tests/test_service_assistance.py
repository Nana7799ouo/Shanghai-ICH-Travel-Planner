import sys
import unittest
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

sys.path.insert(0, str(Path(__file__).parents[1] / 'backend'))
from app.ai.planner import Plan
from app.ai.router import router
from app.ai.theme_routes import NATURE
from app.auth import issue_token
from app.database import Base, get_db
from app.models import User


class ServiceAssistanceTests(unittest.TestCase):
    def setUp(self):
        engine = create_engine('sqlite://', poolclass=StaticPool, connect_args={'check_same_thread': False})
        self.addCleanup(engine.dispose)
        Base.metadata.create_all(engine)
        application = FastAPI()
        application.include_router(router)

        def database():
            with Session(engine) as db:
                yield db

        application.dependency_overrides[get_db] = database
        self.client = TestClient(application)
        self.addCleanup(self.client.close)
        with Session(engine) as db:
            users = [User(username=name, name=name, password='', phone='', role=role)
                     for name, role in [('访客', 'user'), ('另一位访客', 'user'), ('客服', 'admin')]]
            db.add_all(users)
            db.flush()
            self.headers = [dict(Authorization='Bearer ' + issue_token(db, user)) for user in users]
            content = dict(
                schema_version='trip-v1', language='zh', title='国际饭店亲子路线',
                status='submitted', user_confirmation={'confirmed': True}, days=[
                    dict(activity_date='2026-11-20', proposal=dict(sections=dict(stop_cards=[
                        dict(venue_id=NATURE, name='上海自然博物馆', address='北京西路510号'),
                    ]))),
                ],
            )
            db.add_all([Plan(id=id, user_id=users[0].id, session_id=id, version=1, content=value)
                        for id, value in [('confirmed', content),
                                          ('next-version', content),
                                          ('draft', {**content, 'status': 'editing', 'user_confirmation': {'confirmed': False}})]])
            db.commit()

    def test_guest_staff_checklist_round_trip(self):
        guest, stranger, admin = self.headers
        url = '/api/plans/confirmed/assistance'
        staff_url = '/api/admin/service-assistance'
        data = self.client.get(url, headers=guest).json()['data']
        project = next(name for name in data['venues'][0]['projects'] if '化石挖掘' in name)
        request = dict(venue_id=NATURE, project=project, kind='booking', goal='核查参加身高、场次和购票方式')
        self.assertEqual(self.client.get(url, headers=stranger).status_code, 404)
        self.assertEqual(self.client.get(staff_url, headers=guest).status_code, 403)
        self.assertEqual(self.client.post('/api/plans/draft/assistance', headers=guest,
                                         json={'items': [request]}).status_code, 409)
        foreign_request = {**request, 'venue_id': 'another-venue'}
        self.assertEqual(self.client.post(url, headers=guest, json={'items': [foreign_request]}).status_code, 422)

        for _ in range(2):
            data = self.client.post(url, headers=guest, json={'items': [request]}).json()['data']
            self.assertEqual(len(data['requests']), 1)
        pending = self.client.get(staff_url+'?status=pending', headers=admin).json()['data']['list'][0]
        self.assertEqual((pending['goal'], pending['dates']), (request['goal'], ['2026-11-20']))
        self.assertTrue(pending['phones'])
        self.assertTrue(pending['self_only'])
        self.assertFalse(pending['processed'])

        result = dict(verification='verified', booked_by='self', channel='online', price='展项免费',
                      activity_time='13:30–14:00，查当日场次', entry_exit='检票入馆后预约', notes='限身高 1.0–1.3 米儿童')
        update = dict(version=pending['version'], processed=True, result=result)
        path = staff_url+'/'+pending['id']
        unsafe = {**update, 'result': {**result, 'booked_by': 'hotel'}}
        self.assertEqual(self.client.patch(path, headers=admin, json=unsafe).status_code, 422)
        self.assertEqual(self.client.patch(path, headers=guest, json=update).status_code, 403)
        handled = self.client.patch(path, headers=admin, json=update).json()['data']
        self.assertTrue(handled['processed'])
        self.assertEqual(self.client.patch(path, headers=admin, json=update).status_code, 409)
        published = self.client.get(url, headers=guest).json()['data']['requests'][0]
        self.assertEqual(published['result'], result)
        self.assertFalse(self.client.get('/api/plans/next-version/assistance', headers=guest).json()['data']['requests'])
        listed = self.client.get('/api/plans', headers=guest).json()['data']['list']
        self.assertEqual(next(row for row in listed if row['id'] == 'confirmed')['assistance'], {'requested': 1, 'processed': 1})

        response = self.client.patch(path, headers=admin, json=dict(version=handled['version'], processed=False))
        self.assertEqual(response.status_code, 200)
        reopened = self.client.get(url, headers=guest).json()['data']['requests'][0]
        self.assertFalse(reopened['processed'])
        self.assertIsNone(reopened['result'])
        self.assertEqual(response.json()['data']['result'], result)


if __name__ == '__main__':
    unittest.main()
