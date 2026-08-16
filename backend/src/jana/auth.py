import hashlib
import secrets
from datetime import UTC, datetime, timedelta

from fastapi import Cookie, Depends, HTTPException, Response, status
from pwdlib import PasswordHash
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from jana.config import Settings
from jana.models import AppSetting, AuthSession

PASSWORD_KEY = "password_hash"
SESSION_COOKIE = "jana_session"
password_hash = PasswordHash.recommended()


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def is_configured(session: Session) -> bool:
    return session.get(AppSetting, PASSWORD_KEY) is not None


def configure_password(session: Session, password: str) -> None:
    if is_configured(session):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Jana já foi configurada.")
    session.add(AppSetting(key=PASSWORD_KEY, value=password_hash.hash(password)))
    session.commit()


def verify_password(session: Session, password: str) -> bool:
    setting = session.get(AppSetting, PASSWORD_KEY)
    return bool(setting and password_hash.verify(password, setting.value))


def is_authenticated(session: Session, token: str | None) -> bool:
    if not token:
        return False
    auth_session = session.scalar(
        select(AuthSession).where(AuthSession.token_hash == _token_hash(token))
    )
    if not auth_session:
        return False
    expires_at = auth_session.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=UTC)
    return expires_at > datetime.now(UTC)


def create_auth_session(session: Session, settings: Settings, response: Response) -> None:
    token = secrets.token_urlsafe(32)
    expires_at = datetime.now(UTC) + timedelta(hours=settings.session_hours)
    session.add(AuthSession(token_hash=_token_hash(token), expires_at=expires_at))
    session.commit()
    response.set_cookie(
        SESSION_COOKIE,
        token,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="strict",
        max_age=settings.session_hours * 3600,
        path="/",
    )


def delete_auth_session(session: Session, token: str | None, response: Response) -> None:
    if token:
        session.execute(delete(AuthSession).where(AuthSession.token_hash == _token_hash(token)))
        session.commit()
    response.delete_cookie(SESSION_COOKIE, path="/")


def auth_dependency(get_session):
    def _require_auth(
        token: str | None = Cookie(default=None, alias=SESSION_COOKIE),
        session: Session = Depends(get_session),
    ) -> None:
        if not token:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED, detail="Autenticação necessária."
            )
        auth_session = session.scalar(
            select(AuthSession).where(AuthSession.token_hash == _token_hash(token))
        )
        expires_at = auth_session.expires_at if auth_session else None
        if not expires_at:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Sessão inválida.")
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=UTC)
        if expires_at <= datetime.now(UTC):
            session.delete(auth_session)
            session.commit()
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Sessão expirada.")

    return _require_auth
