from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Response, status
from gridfs import GridFSBucket
from gridfs.errors import NoFile
from pymongo.database import Database

from app.database.mongo import get_database
from app.models.serialization import serialize_document
from app.schemas.auth import UserProfileUpdate
from app.schemas.users import AccountDeleteRequest
from app.utils.security import get_current_user, verify_password

router = APIRouter(prefix="/users", tags=["users"])
USER_DATA_COLLECTIONS = (
    "refresh_tokens",
    "email_tokens",
    "transactions",
    "categories",
    "budgets",
    "savings_goals",
    "savings_contributions",
    "trips",
    "itineraries",
    "receipts",
    "notifications",
    "ai_conversations",
    "user_settings",
    "expense_splits",
    "settlements",
    "bookings",
    "travel_documents",
    "checklists",
)


@router.get("/me")
def get_profile(user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    return {
        "id": str(user["_id"]),
        "name": user["name"],
        "email": user["email"],
        "base_currency": user.get("base_currency", "SGD"),
        "created_at": user["created_at"].isoformat(),
    }


@router.patch("/me")
def update_profile(
    payload: UserProfileUpdate,
    user: dict[str, Any] = Depends(get_current_user),
    database: Database = Depends(get_database),
) -> dict[str, Any]:
    updates = payload.model_dump(exclude_unset=True, exclude_none=True)
    if not updates:
        raise HTTPException(status_code=422, detail="Provide at least one profile field to update.")
    if updates.get("base_currency") != user.get("base_currency") and "base_currency" in updates:
        if database.transactions.find_one({"user_id": user["_id"]}):
            raise HTTPException(
                status_code=409,
                detail="Base currency cannot be changed after transactions exist; use display currency preferences.",
            )
    updates["updated_at"] = datetime.now(timezone.utc)
    database.users.update_one({"_id": user["_id"]}, {"$set": updates})
    return get_profile(database.users.find_one({"_id": user["_id"]}))


@router.delete("/me", status_code=status.HTTP_204_NO_CONTENT)
def delete_account(
    payload: AccountDeleteRequest,
    user: dict[str, Any] = Depends(get_current_user),
    database: Database = Depends(get_database),
) -> Response:
    if not verify_password(payload.password, user["password_hash"]):
        raise HTTPException(status_code=400, detail="Password is incorrect.")
    receipt_bucket = GridFSBucket(database, bucket_name="private_receipts")
    for receipt in database.receipts.find(
        {"user_id": user["_id"]},
        {"file_id": 1},
    ):
        file_id = receipt.get("file_id")
        if file_id is not None:
            try:
                receipt_bucket.delete(file_id)
            except NoFile:
                pass
    for collection_name in USER_DATA_COLLECTIONS:
        database[collection_name].delete_many({"user_id": user["_id"]})
    database.users.delete_one({"_id": user["_id"]})
    return Response(status_code=status.HTTP_204_NO_CONTENT)
