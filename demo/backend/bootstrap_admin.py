"""One-time local admin creation; credentials are never hardcoded."""
import argparse, json, secrets
from pathlib import Path
from app.import_data import initialize_data
from app.database import SessionLocal, DEMO_ROOT
from app.models import User
from app.auth import hash_password
from sqlalchemy import select

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--username',default='demo_admin')
    parser.add_argument('--phone',required=True)
    parser.add_argument('--credentials-file',default=str(DEMO_ROOT/'data/database/local-admin-credentials.json'))
    args=parser.parse_args()
    initialize_data()
    target=Path(args.credentials_file).resolve()
    if target.exists(): raise SystemExit('Credential file already exists; refusing overwrite.')
    password=secrets.token_urlsafe(18)
    with SessionLocal() as db:
        if db.scalar(select(User).where(User.username==args.username)): raise SystemExit('User already exists; use password reset, not bootstrap.')
        db.add(User(username=args.username,password=hash_password(password),name='本地演示管理员',phone=args.phone,role='admin',status=1)); db.commit()
    target.parent.mkdir(parents=True,exist_ok=True)
    with target.open('x',encoding='utf-8') as f: json.dump({'username':args.username,'password':password,'login_url':'http://127.0.0.1:5174/login'},f,ensure_ascii=False,indent=2)
    print('Admin created. Read local credentials file: '+str(target))
if __name__=='__main__': main()
