from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pymongo.database import Database

from app.database.mongo import get_database
from app.models.serialization import serialize_document
from app.schemas.settings import UserSettingsUpdate
from app.utils.security import get_current_user

router = APIRouter(prefix="/users/me/settings", tags=["settings"])
DEFAULT_SETTINGS = {
    "preferred_currency": None,
    "theme": "light",
    "notifications_enabled": True,
    "budget_alerts_enabled": True,
    "trip_reminders_enabled": True,
}


@router.get("")
def get_user_settings(
    user: dict[str, Any] = Depends(get_current_user),
    database: Database = Depends(get_database),
) -> dict[str, Any]:
    settings = database.user_settings.find_one({"user_id": user["_id"]})
    if settings is None:
        return {
            "user_id": str(user["_id"]),
            **{
                key: value if value is not None else user.get("base_currency", "SGD")
                for key, value in DEFAULT_SETTINGS.items()
            },
        }
    result = serialize_document(settings)
    if result.get("preferred_currency") is None:
        result["preferred_currency"] = user.get("base_currency", "SGD")
    return result


@router.patch("")
def update_user_settings(
    payload: UserSettingsUpdate,
    user: dict[str, Any] = Depends(get_current_user),
    database: Database = Depends(get_database),
) -> dict[str, Any]:
    updates = payload.model_dump(exclude_unset=True)
    if not updates:
        raise HTTPException(status_code=422, detail="Provide at least one setting to update.")
    now = datetime.now(timezone.utc)
    database.user_settings.update_one(
        {"user_id": user["_id"]},
        {
            "$set": {**updates, "updated_at": now},
            "$setOnInsert": {"user_id": user["_id"], "created_at": now},
        },
        upsert=True,
    )
    return get_user_settings(user, database)
