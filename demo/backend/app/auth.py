import hashlib, hmac, secrets, time
from fastapi import Depends, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session
from .database import get_db
from .models import User, AuthToken
security = HTTPBearer(auto_error=False)
def hash_password(password):
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=16384, r=8, p=1)
    return 'scrypt$' + salt.hex() + '$' + digest.hex()
def verify_password(password, stored):
    try:
        _, salt, digest = stored.split('$')
        actual = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=16384, r=8, p=1)
        return hmac.compare_digest(actual.hex(), digest)
    except (ValueError, TypeError):
        return False
def token_digest(token):
    return hashlib.sha256(token.encode()).hexdigest()
def issue_token(db, user):
    token = secrets.token_urlsafe(40)
    db.add(AuthToken(token_hash=token_digest(token), user_id=user.id, expires_at=time.time()+43200))
    db.commit()
    return token
def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(security), db: Session = Depends(get_db)):
    if not credentials or credentials.scheme.lower() != 'bearer':
        raise HTTPException(401, '请先登录')
    token = db.get(AuthToken, token_digest(credentials.credentials))
    user = db.get(User, token.user_id) if token and token.expires_at > time.time() else None
    if not user or user.status != 1:
        raise HTTPException(401, '登录已过期或账号已停用')
    return user
def require_admin(user: User = Depends(get_current_user)):
    if user.role != 'admin':
        raise HTTPException(403, '需要管理员权限')
    return user
