import hashlib
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import uuid4

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jwt import InvalidTokenError
from pymongo.database import Database

from app.config.settings import get_settings
from app.database.mongo import get_database

password_hasher = PasswordHasher()
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login")


def hash_password(password: str) -> str:
    return password_hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return password_hasher.verify(password_hash, password)
    except (VerifyMismatchError, InvalidHashError):
        return False


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def create_token(user_id: str, session_id: str, token_type: str, expires_at: datetime) -> str:
    settings = get_settings()
    if len(settings.jwt_secret_key) < 32:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Authentication is not configured. Set a strong JWT_SECRET_KEY.",
        )
    now = datetime.now(timezone.utc)
    claims: dict[str, Any] = {
        "sub": user_id,
        "sid": session_id,
        "type": token_type,
        "jti": str(uuid4()),
        "iat": now,
        "exp": expires_at,
    }
    return jwt.encode(claims, settings.jwt_secret_key, algorithm="HS256")


def create_refresh_token(
    user_id: str, session_id: str, expires_at: datetime
) -> str:
    return create_token(user_id, session_id, "refresh", expires_at)


def create_access_token(user_id: str, session_id: str) -> str:
    settings = get_settings()
    return create_token(
        user_id,
        session_id,
        "access",
        datetime.now(timezone.utc) + timedelta(minutes=settings.access_token_minutes),
    )


def create_session_id() -> str:
    return secrets.token_urlsafe(32)


def get_current_user(
    token: str = Depends(oauth2_scheme),
    database: Database = Depends(get_database),
) -> dict[str, Any]:
    settings = get_settings()
    if len(settings.jwt_secret_key) < 32:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Authentication is not configured.",
        )
    try:
        claims = jwt.decode(token, settings.jwt_secret_key, algorithms=["HS256"])
    except InvalidTokenError as error:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired access token.",
            headers={"WWW-Authenticate": "Bearer"},
        ) from error

    if claims.get("type") != "access":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid access token.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user = database.users.find_one({"_id": _object_id(claims.get("sub"))})
    session = database.refresh_tokens.find_one(
        {
            "_id": claims.get("sid"),
            "user_id": _object_id(claims.get("sub")),
            "expires_at": {"$gt": datetime.now(timezone.utc)},
        }
    )
    if user is None or session is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session is no longer active.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user


def _object_id(value: Any):
    from bson import ObjectId

    if not isinstance(value, str) or not ObjectId.is_valid(value):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid access token.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return ObjectId(value)
