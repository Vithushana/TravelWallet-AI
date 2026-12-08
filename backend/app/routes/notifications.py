from datetime import datetime, timezone
from typing import Any

from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, Response, status
from pymongo import DESCENDING
from pymongo.database import Database

from app.database.mongo import get_database
from app.models.serialization import serialize_document
from app.utils.security import get_current_user

router = APIRouter(prefix="/notifications", tags=["notifications"])


@router.get("")
def list_notifications(
    unread_only: bool = False,
    user: dict[str, Any] = Depends(get_current_user),
    database: Database = Depends(get_database),
) -> list[dict[str, Any]]:
    query: dict[str, Any] = {"user_id": user["_id"]}
    if unread_only:
        query["read_at"] = None
    return [
        serialize_document(item)
        for item in database.notifications.find(query).sort("created_at", DESCENDING).limit(100)
    ]


@router.patch("/{notification_id}/read")
def mark_notification_read(
    notification_id: str,
    user: dict[str, Any] = Depends(get_current_user),
    database: Database = Depends(get_database),
) -> dict[str, Any]:
    if not ObjectId.is_valid(notification_id):
        raise HTTPException(status_code=404, detail="Notification not found.")
    updated = database.notifications.find_one_and_update(
        {"_id": ObjectId(notification_id), "user_id": user["_id"]},
        {"$set": {"read_at": datetime.now(timezone.utc)}},
        return_document=True,
    )
    if updated is None:
        raise HTTPException(status_code=404, detail="Notification not found.")
    return serialize_document(updated)


@router.post("/read-all", status_code=status.HTTP_204_NO_CONTENT)
def mark_all_read(
    user: dict[str, Any] = Depends(get_current_user),
    database: Database = Depends(get_database),
) -> Response:
    database.notifications.update_many(
        {"user_id": user["_id"], "read_at": None},
        {"$set": {"read_at": datetime.now(timezone.utc)}},
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)
