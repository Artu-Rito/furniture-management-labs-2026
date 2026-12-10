import hashlib
import secrets
from datetime import datetime, timedelta, timezone

import bcrypt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from src.database import get_session
from src.models import Token, User

bearer = HTTPBearer(auto_error=False)


def hash_password(password):
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt(rounds=12)).decode()


def token_digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def issue_token(session, user):
    raw = secrets.token_urlsafe(32)
    session.add(
        Token(
            digest=token_digest(raw),
            user_id=user.id,
            expires_at=datetime.now(timezone.utc) + timedelta(hours=8),
        )
    )
    return {"access_token": raw, "token_type": "bearer", "expires_in": 28800}


def current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    session: Session = Depends(get_session),
):
    if credentials is None:
        raise HTTPException(401, "требуется авторизация")
    token = session.scalar(
        select(Token).where(
            Token.digest == token_digest(credentials.credentials),
            Token.expires_at > datetime.now(timezone.utc),
        )
    )
    if token is None:
        raise HTTPException(401, "недействительный или просроченный токен")
    return session.get(User, token.user_id)


def manager(user: User = Depends(current_user)):
    if user.role != "manager":
        raise HTTPException(403, "нужна роль менеджера")
    return user
