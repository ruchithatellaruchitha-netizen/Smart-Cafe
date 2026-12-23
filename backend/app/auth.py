"""Local session authentication for the pilot.

Passwords are stored as salted PBKDF2 hashes. Sessions use an HTTP-only cookie.
Every write must also send the session CSRF token in ``X-CSRF-Token``.
This local provider can be replaced by campus OIDC later without changing roles.
"""

from __future__ import annotations

import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from .config import COOKIE_SECURE, SESSION_COOKIE_NAME, SESSION_TTL_HOURS
from .db import get_db
from .models import AuthSession, User

PBKDF2_ITERATIONS = 200_000


def _as_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), PBKDF2_ITERATIONS)
    return f"pbkdf2_sha256${PBKDF2_ITERATIONS}${salt}${digest.hex()}"


def verify_password(password: str, encoded: str) -> bool:
    try:
        algorithm, iterations, salt, expected = encoded.split("$", 3)
        if algorithm != "pbkdf2_sha256":
            return False
        digest = hashlib.pbkdf2_hmac(
            "sha256",
            password.encode("utf-8"),
            salt.encode("utf-8"),
            int(iterations),
        )
        return hmac.compare_digest(digest.hex(), expected)
    except (ValueError, TypeError):
        return False


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def create_session(db: Session, user: User, now: datetime) -> tuple[str, AuthSession]:
    raw_token = secrets.token_urlsafe(32)
    session = AuthSession(
        token_hash=hash_token(raw_token),
        csrf_token=secrets.token_urlsafe(24),
        user_id=user.id,
        created_at=now,
        expires_at=now + timedelta(hours=SESSION_TTL_HOURS),
    )
    db.add(session)
    return raw_token, session


def set_session_cookie(response, token: str) -> None:
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=token,
        httponly=True,
        samesite="lax",
        secure=COOKIE_SECURE,
        max_age=SESSION_TTL_HOURS * 3600,
        path="/",
    )


def clear_session_cookie(response) -> None:
    response.delete_cookie(key=SESSION_COOKIE_NAME, path="/")


def _session_user(request: Request, db: Session) -> tuple[User, AuthSession]:
    token = request.cookies.get(SESSION_COOKIE_NAME)
    if not token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required")

    session = db.query(AuthSession).filter(AuthSession.token_hash == hash_token(token)).first()
    now = datetime.now(timezone.utc)
    if session is None or _as_utc(session.expires_at) <= now:
        if session is not None:
            db.delete(session)
            db.commit()
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session expired or invalid")

    user = db.get(User, session.user_id)
    if user is None or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Account is not active")

    request.state.auth_session = session
    return user, session


def get_current_user(request: Request, db: Session = Depends(get_db)) -> User:
    user, _ = _session_user(request, db)
    return user


def require_staff(request: Request, db: Session = Depends(get_db)) -> User:
    user, _ = _session_user(request, db)
    if user.role != "staff":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Staff role required")
    return user


def require_csrf(request: Request) -> None:
    session = getattr(request.state, "auth_session", None)
    supplied = request.headers.get("X-CSRF-Token")
    if session is None or not supplied or not hmac.compare_digest(supplied, session.csrf_token):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Invalid or missing CSRF token")


def require_authenticated_csrf(request: Request, db: Session = Depends(get_db)) -> User:
    user, _ = _session_user(request, db)
    require_csrf(request)
    return user


def require_staff_csrf(request: Request, db: Session = Depends(get_db)) -> User:
    user, _ = _session_user(request, db)
    if user.role != "staff":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Staff role required")
    require_csrf(request)
    return user
