from datetime import datetime, timezone
from typing import Any

from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, status
from pymongo import DESCENDING
from pymongo.database import Database

from app.database.mongo import get_database
from app.models.serialization import serialize_document
from app.routes.transactions import dashboard_summary
from app.schemas.ai import AssistantQuestion, ItinerarySaveRequest, TravelPlanRequest
from app.services.gemini import answer_financial_question, generate_travel_plan
from app.utils.security import get_current_user

router = APIRouter(tags=["ai", "itineraries"])


@router.post("/ai/travel-plan")
def create_ai_travel_plan(
    payload: TravelPlanRequest,
    user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    return generate_travel_plan(payload)


@router.post("/ai/assistant")
def ask_financial_assistant(
    payload: AssistantQuestion,
    user: dict[str, Any] = Depends(get_current_user),
    database: Database = Depends(get_database),
) -> dict[str, str]:
    verified_summary = dashboard_summary(None, user, database)
    return {"answer": answer_financial_question(payload.question, verified_summary)}


@router.get("/trips/{trip_id}/itinerary")
def get_itinerary(
    trip_id: str,
    user: dict[str, Any] = Depends(get_current_user),
    database: Database = Depends(get_database),
) -> dict[str, Any]:
    trip = _get_trip(trip_id, user, database)
    itinerary = database.itineraries.find_one(
        {"user_id": user["_id"], "trip_id": trip["_id"]},
        sort=[("version", DESCENDING)],
    )
    if itinerary is None:
        raise HTTPException(status_code=404, detail="No itinerary has been saved for this trip.")
    return serialize_document(itinerary)


@router.put("/trips/{trip_id}/itinerary", status_code=status.HTTP_201_CREATED)
def save_itinerary(
    trip_id: str,
    payload: ItinerarySaveRequest,
    user: dict[str, Any] = Depends(get_current_user),
    database: Database = Depends(get_database),
) -> dict[str, Any]:
    trip = _get_trip(trip_id, user, database)
    if len(str(payload.content).encode("utf-8")) > 150_000:
        raise HTTPException(status_code=413, detail="Itinerary content is too large.")
    previous = database.itineraries.find_one(
        {"user_id": user["_id"], "trip_id": trip["_id"]},
        sort=[("version", DESCENDING)],
    )
    document = {
        "user_id": user["_id"],
        "trip_id": trip["_id"],
        "version": (previous.get("version", 0) + 1) if previous else 1,
        "content": payload.content,
        "generated_by": payload.generated_by,
        "created_at": datetime.now(timezone.utc),
        "updated_at": datetime.now(timezone.utc),
    }
    document["_id"] = database.itineraries.insert_one(document).inserted_id
    return serialize_document(document)


def _get_trip(trip_id: str, user: dict[str, Any], database: Database) -> dict[str, Any]:
    if not ObjectId.is_valid(trip_id):
        raise HTTPException(status_code=404, detail="Trip not found.")
    trip = database.trips.find_one({"_id": ObjectId(trip_id), "user_id": user["_id"]})
    if trip is None:
        raise HTTPException(status_code=404, detail="Trip not found.")
    return trip
