"""Verify documented logins, repeat setup, reset and role isolation."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'backend'))
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from assessment_accounts import ACCOUNTS, create_assessment_accounts
from app.auth import hash_password, verify_password
from app.database import Base, get_db
from app.main import app
from app.models import User


class AssessmentAccountsTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine('sqlite://', connect_args={'check_same_thread': False}, poolclass=StaticPool)
        Base.metadata.create_all(self.engine)
        self.Session = sessionmaker(bind=self.engine, expire_on_commit=False)
        def database():
            with self.Session() as db:
                yield db
        app.dependency_overrides[get_db] = database
        self.client = TestClient(app)

    def tearDown(self):
        app.dependency_overrides.clear()
        self.engine.dispose()

    def setup_accounts(self, reset=False):
        with self.Session() as db:
            return create_assessment_accounts(db, reset)

    def login(self, account):
        response = self.client.post('/api/auth/login', json={key: account[key] for key in ('username', 'password')})
        self.assertEqual(response.status_code, 200)
        return {'Authorization': 'Bearer ' + response.json()['data']['token']}

    def test_documented_passwords_login_with_separate_roles(self):
        self.setup_accounts()
        guest = self.login(ACCOUNTS[0])
        admin = self.login(ACCOUNTS[1])
        self.assertEqual(self.client.get('/api/admin/users', headers=guest).status_code, 403)
        self.assertEqual(self.client.get('/api/admin/users', headers=admin).status_code, 200)
        self.assertEqual(self.client.get('/api/auth/me', headers=guest).json()['data']['role'], 'user')

    def test_repeat_setup_retains_accounts_profiles_and_sessions(self):
        self.setup_accounts()
        admin = self.login(ACCOUNTS[1])
        with self.Session() as db:
            user = db.scalar(select(User).where(User.username == ACCOUNTS[0]['username']))
            user.name = 'Changed display name'
            db.commit()
            before = {u.username: (u.id, u.password) for u in db.scalars(select(User))}
        self.assertTrue(all(value == 'already configured' for value in self.setup_accounts().values()))
        with self.Session() as db:
            self.assertEqual(before, {u.username: (u.id, u.password) for u in db.scalars(select(User))})
            self.assertEqual(db.scalar(select(User).where(User.username == ACCOUNTS[0]['username'])).name, 'Changed display name')
        self.assertEqual(self.client.get('/api/auth/me', headers=admin).status_code, 200)

    def test_explicit_reset_restores_password_and_invalidates_previous_sessions(self):
        self.setup_accounts()
        admin = self.login(ACCOUNTS[1])
        with self.Session() as db:
            user = db.scalar(select(User).where(User.username == ACCOUNTS[1]['username']))
            user.password = hash_password('different-password')
            db.commit()
        with self.assertRaisesRegex(ValueError, 'different password'):
            self.setup_accounts()
        self.setup_accounts(reset=True)
        self.assertEqual(self.client.get('/api/auth/me', headers=admin).status_code, 401)
        self.login(ACCOUNTS[1])

    def test_setup_does_not_promote_a_colliding_normal_user(self):
        with self.Session() as db:
            db.add(User(username=ACCOUNTS[1]['username'], password=hash_password('original-password'),
                        name='Existing user', phone='10000000002', role='user', status=1))
            db.commit()
        with self.assertRaisesRegex(ValueError, 'different role/status'):
            self.setup_accounts(reset=True)
        with self.Session() as db:
            users = list(db.scalars(select(User)))
            self.assertEqual(len(users), 1)
            self.assertEqual(users[0].role, 'user')
            self.assertTrue(verify_password('original-password', users[0].password))


if __name__ == '__main__':
    unittest.main()
