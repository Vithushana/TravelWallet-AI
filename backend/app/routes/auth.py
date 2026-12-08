import logging
import secrets
import smtplib
from datetime import datetime, timedelta, timezone
from typing import Any

import jwt
from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from jwt import InvalidTokenError
from pymongo.database import Database
from pymongo.errors import DuplicateKeyError

from app.config.settings import get_settings
from app.database.mongo import get_database
from app.models.serialization import serialize_document
from app.schemas.auth import (
    ChangePasswordRequest,
    ForgotPasswordRequest,
    LoginRequest,
    RegisterRequest,
    ResetPasswordRequest,
)
from app.services.email import deliver_email
from app.utils.security import (
    create_access_token,
    create_refresh_token,
    create_session_id,
    get_current_user,
    hash_password,
    hash_token,
    verify_password,
)

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/auth", tags=["authentication"])
REFRESH_COOKIE = "travelwallet_refresh"
DEFAULT_CATEGORIES = {
    "income": ("Salary", "Freelance", "Business", "Investments", "Gifts", "Other"),
    "expense": (
        "Food",
        "Transport",
        "Rent",
        "Shopping",
        "Healthcare",
        "Education",
        "Entertainment",
        "Utilities",
        "Travel",
        "Subscriptions",
        "Other",
    ),
}


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _as_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def _public_user(user: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": str(user["_id"]),
        "name": user["name"],
        "email": user["email"],
        "base_currency": user.get("base_currency", "SGD"),
        "created_at": user["created_at"].isoformat(),
    }


def _set_refresh_cookie(response: Response, token: str, remember_me: bool, max_age: int) -> None:
    settings = get_settings()
    response.set_cookie(
        key=REFRESH_COOKIE,
        value=token,
        max_age=max_age if remember_me else None,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
        path="/api/v1/auth",
    )


def _new_email_token(database: Database, user_id: ObjectId, token_type: str) -> str:
    raw_token = secrets.token_urlsafe(36)
    database.email_tokens.insert_one(
        {
            "_id": hash_token(raw_token),
            "user_id": user_id,
            "type": token_type,
            "expires_at": _utcnow() + timedelta(hours=1),
            "created_at": _utcnow(),
        }
    )
    return raw_token


def _deliver_link(email: str, subject: str, route: str, token: str) -> bool:
    settings = get_settings()
    link = f"{settings.frontend_base_url.rstrip('/')}/{route}?token={token}"
    try:
        return deliver_email(email, subject, f"Use this one-time link within 1 hour:\n\n{link}\n")
    except (OSError, smtplib.SMTPException) as error:
        logger.warning("Unable to deliver account email (%s).", type(error).__name__)
        return False


def _create_session(
    response: Response,
    database: Database,
    user: dict[str, Any],
    remember_me: bool,
) -> dict[str, Any]:
    settings = get_settings()
    session_id = create_session_id()
    lifetime = timedelta(days=settings.refresh_token_days if remember_me else 1)
    expires_at = _utcnow() + lifetime
    refresh_token = create_refresh_token(str(user["_id"]), session_id, expires_at)
    database.refresh_tokens.insert_one(
        {
            "_id": session_id,
            "user_id": user["_id"],
            "token_hash": hash_token(refresh_token),
            "expires_at": expires_at,
            "remember_me": remember_me,
            "created_at": _utcnow(),
        }
    )
    _set_refresh_cookie(response, refresh_token, remember_me, int(lifetime.total_seconds()))
    return {"access_token": create_access_token(str(user["_id"]), session_id), "token_type": "bearer", "user": _public_user(user)}


@router.post("/register", status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, database: Database = Depends(get_database)) -> dict[str, Any]:
    now = _utcnow()
    user = {
        "name": payload.name,
        "email": payload.email,
        "password_hash": hash_password(payload.password),
        "base_currency": "SGD",
        "created_at": now,
        "updated_at": now,
    }
    try:
        result = database.users.insert_one(user)
    except DuplicateKeyError as error:
        raise HTTPException(status_code=409, detail="An account with this email already exists.") from error
    user["_id"] = result.inserted_id

    database.categories.insert_many(
        [
            {
                "user_id": result.inserted_id,
                "name": name,
                "kind": kind,
                "is_default": True,
                "created_at": now,
                "updated_at": now,
            }
            for kind, names in DEFAULT_CATEGORIES.items()
            for name in names
        ]
    )
    return {
        "message": "Account created. You can sign in now.",
        "user": _public_user(user),
    }


@router.post("/login")
def login(
    payload: LoginRequest,
    response: Response,
    database: Database = Depends(get_database),
) -> dict[str, Any]:
    user = database.users.find_one({"email": payload.email})
    if user is None or not verify_password(payload.password, user.get("password_hash", "")):
        raise HTTPException(status_code=401, detail="Email or password is incorrect.")
    return _create_session(response, database, user, payload.remember_me)


@router.post("/refresh")
def refresh_session(
    request: Request,
    response: Response,
    database: Database = Depends(get_database),
) -> dict[str, Any]:
    raw_token = request.cookies.get(REFRESH_COOKIE)
    settings = get_settings()
    if not raw_token or len(settings.jwt_secret_key) < 32:
        raise HTTPException(status_code=401, detail="No active session.")
    try:
        claims = jwt.decode(raw_token, settings.jwt_secret_key, algorithms=["HS256"])
    except InvalidTokenError as error:
        response.delete_cookie(REFRESH_COOKIE, path="/api/v1/auth")
        raise HTTPException(status_code=401, detail="Refresh session is invalid or expired.") from error

    if claims.get("type") != "refresh":
        raise HTTPException(status_code=401, detail="Invalid refresh token.")
    session = database.refresh_tokens.find_one(
        {"_id": claims.get("sid"), "user_id": ObjectId(claims.get("sub"))}
    )
    if (
        session is None
        or _as_utc(session["expires_at"]) <= _utcnow()
        or not secrets.compare_digest(session["token_hash"], hash_token(raw_token))
    ):
        response.delete_cookie(REFRESH_COOKIE, path="/api/v1/auth")
        raise HTTPException(status_code=401, detail="Refresh session is no longer active.")

    remember_me = bool(session.get("remember_me"))
    lifetime = timedelta(days=settings.refresh_token_days if remember_me else 1)
    expires_at = _utcnow() + lifetime
    rotated = create_refresh_token(claims["sub"], claims["sid"], expires_at)
    updated = database.refresh_tokens.update_one(
        {"_id": session["_id"], "token_hash": session["token_hash"]},
        {
            "$set": {
                "token_hash": hash_token(rotated),
                "expires_at": expires_at,
                "updated_at": _utcnow(),
            }
        },
    )
    if updated.modified_count != 1:
        raise HTTPException(status_code=401, detail="Refresh session was already rotated.")

    user = database.users.find_one({"_id": session["user_id"]})
    if user is None:
        database.refresh_tokens.delete_one({"_id": session["_id"]})
        raise HTTPException(status_code=401, detail="Account is unavailable.")
    _set_refresh_cookie(response, rotated, remember_me, int(lifetime.total_seconds()))
    return {
        "access_token": create_access_token(str(user["_id"]), session["_id"]),
        "token_type": "bearer",
        "user": _public_user(user),
    }


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(
    request: Request,
    response: Response,
    database: Database = Depends(get_database),
) -> Response:
    raw_token = request.cookies.get(REFRESH_COOKIE)
    settings = get_settings()
    if raw_token and len(settings.jwt_secret_key) >= 32:
        try:
            claims = jwt.decode(raw_token, settings.jwt_secret_key, algorithms=["HS256"])
            database.refresh_tokens.delete_one(
                {
                    "_id": claims.get("sid"),
                    "token_hash": hash_token(raw_token),
                }
            )
        except InvalidTokenError:
            pass
    response.delete_cookie(REFRESH_COOKIE, path="/api/v1/auth")
    response.status_code = status.HTTP_204_NO_CONTENT
    return response


@router.post("/forgot-password")
def forgot_password(
    payload: ForgotPasswordRequest, database: Database = Depends(get_database)
) -> dict[str, str]:
    user = database.users.find_one({"email": payload.email})
    if user:
        token = _new_email_token(database, user["_id"], "reset_password")
        _deliver_link(user["email"], "Reset your TravelWallet AI password", "reset-password", token)
    return {"message": "If an account exists for that email, reset instructions have been sent."}


@router.post("/reset-password")
def reset_password(
    payload: ResetPasswordRequest, database: Database = Depends(get_database)
) -> dict[str, str]:
    now = _utcnow()
    token_doc = database.email_tokens.find_one_and_delete(
        {"_id": hash_token(payload.token), "type": "reset_password", "expires_at": {"$gt": now}}
    )
    if token_doc is None:
        raise HTTPException(status_code=400, detail="Reset link is invalid or expired.")
    database.users.update_one(
        {"_id": token_doc["user_id"]},
        {"$set": {"password_hash": hash_password(payload.new_password), "updated_at": now}},
    )
    database.refresh_tokens.delete_many({"user_id": token_doc["user_id"]})
    return {"message": "Password changed. Sign in with your new password."}


@router.post("/change-password", status_code=status.HTTP_204_NO_CONTENT)
def change_password(
    payload: ChangePasswordRequest,
    response: Response,
    user: dict[str, Any] = Depends(get_current_user),
    database: Database = Depends(get_database),
) -> Response:
    if not verify_password(payload.current_password, user["password_hash"]):
        raise HTTPException(status_code=400, detail="Current password is incorrect.")
    database.users.update_one(
        {"_id": user["_id"]},
        {"$set": {"password_hash": hash_password(payload.new_password), "updated_at": _utcnow()}},
    )
    database.refresh_tokens.delete_many({"user_id": user["_id"]})
    response.delete_cookie(REFRESH_COOKIE, path="/api/v1/auth")
    response.status_code = status.HTTP_204_NO_CONTENT
    return response
