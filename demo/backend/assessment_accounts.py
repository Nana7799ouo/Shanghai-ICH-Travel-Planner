"""Explicit, repeatable creation of the documented local assessment accounts."""
import argparse

from sqlalchemy import delete, select

from app.auth import hash_password, verify_password
from app.database import SessionLocal
from app.import_data import initialize_data
from app.models import AuthToken, User


ACCOUNTS = (
    dict(username='assessment_guest', password='ICH-Guest-2026!',
         name='Assessment guest', phone='10000000001', role='user'),
    dict(username='assessment_admin', password='ICH-Admin-2026!',
         name='Assessment administrator', phone='10000000000', role='admin'),
)


def create_assessment_accounts(db, reset_passwords=False):
    """Leave existing data intact; a password reset must be explicitly requested."""
    existing = {}
    for account in ACCOUNTS:
        user = db.scalar(select(User).where(User.username == account['username']))
        if user:
            if user.role != account['role'] or user.status != 1:
                raise ValueError(f"{user.username} already exists with a different role/status; no accounts changed.")
            if not reset_passwords and not verify_password(account['password'], user.password):
                raise ValueError(f"{user.username} has a different password. Use --reset-assessment-passwords to reset the two assessment accounts.")
            existing[account['username']] = user

    result = {}
    for account in ACCOUNTS:
        user = existing.get(account['username'])
        if user is None:
            values = {key: value for key, value in account.items() if key != 'password'}
            db.add(User(**values, password=hash_password(account['password']), status=1))
            result[account['username']] = 'created'
        elif reset_passwords:
            user.password = hash_password(account['password'])
            db.execute(delete(AuthToken).where(AuthToken.user_id == user.id))
            result[account['username']] = 'password reset; previous sessions signed out'
        else:
            result[account['username']] = 'already configured'
    db.commit()
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reset-passwords', action='store_true')
    args = parser.parse_args()
    initialize_data()
    with SessionLocal() as db:
        result = create_assessment_accounts(db, args.reset_passwords)
    for username, status in result.items():
        print(f'{username}: {status}')
    print('Login details: README.md, Assessment accounts. Local data and saved plans are retained.')


if __name__ == '__main__':
    main()
