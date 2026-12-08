from datetime import date, datetime, time, timezone
from decimal import Decimal, ROUND_HALF_UP
from typing import Any

from bson import ObjectId
from bson.decimal128 import Decimal128
from fastapi import APIRouter, Depends, HTTPException, Response, status
from pymongo import DESCENDING
from pymongo.database import Database

from app.database.mongo import get_database
from app.models.serialization import serialize_document
from app.routes.transactions import _transaction_document
from app.schemas.planning import (
    BudgetCreate,
    BudgetUpdate,
    ContributionCreate,
    SavingsGoalCreate,
    TripCreate,
    TripUpdate,
)
from app.schemas.transactions import TransactionCreate
from app.utils.security import get_current_user

router = APIRouter(tags=["budgets", "savings-goals", "trips"])


def _month_bounds(month: str) -> tuple[datetime, datetime]:
    year, month_number = (int(value) for value in month.split("-"))
    start = datetime(year, month_number, 1, tzinfo=timezone.utc)
    end = datetime(year + (month_number == 12), month_number % 12 + 1, 1, tzinfo=timezone.utc)
    return start, end


def _budget_usage(
    budget: dict[str, Any], database: Database, user_id: ObjectId
) -> Decimal:
    start, end = _month_bounds(budget["month"])
    query: dict[str, Any] = {
        "user_id": user_id,
        "kind": "expense",
        "occurred_at": {"$gte": start, "$lt": end},
    }
    if budget.get("category"):
        query["category"] = budget["category"]
    total = Decimal("0")
    for transaction in database.transactions.find(query, {"base_amount": 1}):
        total += transaction["base_amount"].to_decimal()
    return total


@router.get("/budgets")
def list_budgets(
    user: dict[str, Any] = Depends(get_current_user),
    database: Database = Depends(get_database),
) -> list[dict[str, Any]]:
    result = []
    for budget in database.budgets.find({"user_id": user["_id"]}).sort("month", DESCENDING):
        used = _budget_usage(budget, database, user["_id"])
        item = serialize_document(budget)
        item["used_amount"] = str(used)
        item["remaining_amount"] = str(budget["limit_amount"].to_decimal() - used)
        item["utilization_percent"] = str(
            (used / budget["limit_amount"].to_decimal() * 100).quantize(Decimal("0.1"))
        )
        result.append(item)
    return result


@router.post("/budgets", status_code=status.HTTP_201_CREATED)
def create_budget(
    payload: BudgetCreate,
    user: dict[str, Any] = Depends(get_current_user),
    database: Database = Depends(get_database),
) -> dict[str, Any]:
    if payload.category and not database.categories.find_one(
        {"user_id": user["_id"], "name": payload.category, "kind": "expense"}
    ):
        raise HTTPException(status_code=422, detail="Choose an expense category belonging to this account.")
    if database.budgets.find_one(
        {
            "user_id": user["_id"],
            "month": payload.month,
            "category": payload.category,
        }
    ):
        raise HTTPException(status_code=409, detail="A budget already exists for this month and category.")
    now = datetime.now(timezone.utc)
    budget = {
        "user_id": user["_id"],
        "name": payload.name.strip(),
        "month": payload.month,
        "limit_amount": Decimal128(payload.limit_amount),
        "currency": user.get("base_currency", "SGD"),
        "category": payload.category,
        "created_at": now,
        "updated_at": now,
    }
    budget["_id"] = database.budgets.insert_one(budget).inserted_id
    return serialize_document(budget)


@router.patch("/budgets/{budget_id}")
def update_budget(
    budget_id: str,
    payload: BudgetUpdate,
    user: dict[str, Any] = Depends(get_current_user),
    database: Database = Depends(get_database),
) -> dict[str, Any]:
    if not ObjectId.is_valid(budget_id):
        raise HTTPException(status_code=404, detail="Budget not found.")
    existing = database.budgets.find_one(
        {"_id": ObjectId(budget_id), "user_id": user["_id"]}
    )
    if existing is None:
        raise HTTPException(status_code=404, detail="Budget not found.")
    patch = payload.model_dump(exclude_unset=True)
    if "category" in patch and patch["category"] and not database.categories.find_one(
        {"user_id": user["_id"], "name": patch["category"], "kind": "expense"}
    ):
        raise HTTPException(status_code=422, detail="Choose an expense category belonging to this account.")
    if "limit_amount" in patch:
        patch["limit_amount"] = Decimal128(patch["limit_amount"])
    patch["updated_at"] = datetime.now(timezone.utc)
    database.budgets.update_one({"_id": existing["_id"], "user_id": user["_id"]}, {"$set": patch})
    return serialize_document(database.budgets.find_one({"_id": existing["_id"]}))


@router.delete("/budgets/{budget_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_budget(
    budget_id: str,
    user: dict[str, Any] = Depends(get_current_user),
    database: Database = Depends(get_database),
) -> Response:
    if not ObjectId.is_valid(budget_id):
        raise HTTPException(status_code=404, detail="Budget not found.")
    deleted = database.budgets.delete_one({"_id": ObjectId(budget_id), "user_id": user["_id"]})
    if deleted.deleted_count != 1:
        raise HTTPException(status_code=404, detail="Budget not found.")
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/savings-goals")
def list_savings_goals(
    user: dict[str, Any] = Depends(get_current_user),
    database: Database = Depends(get_database),
) -> list[dict[str, Any]]:
    goals = []
    for goal in database.savings_goals.find({"user_id": user["_id"]}).sort("created_at", DESCENDING):
        item = serialize_document(goal)
        target = goal["target_amount"].to_decimal()
        saved = _goal_contributions(database, user["_id"], goal["_id"])
        item["saved_amount"] = str(saved)
        item["progress_percent"] = str(
            (saved / target * 100).quantize(Decimal("0.1")) if target else Decimal("0")
        )
        item["status"] = "completed" if saved >= target else goal.get("status", "active")
        goals.append(item)
    return goals


def _goal_contributions(database: Database, user_id: ObjectId, goal_id: ObjectId) -> Decimal:
    total = Decimal("0")
    for contribution in database.savings_contributions.find(
        {"user_id": user_id, "goal_id": goal_id}, {"amount": 1}
    ):
        total += contribution["amount"].to_decimal()
    return total


@router.post("/savings-goals", status_code=status.HTTP_201_CREATED)
def create_savings_goal(
    payload: SavingsGoalCreate,
    user: dict[str, Any] = Depends(get_current_user),
    database: Database = Depends(get_database),
) -> dict[str, Any]:
    now = datetime.now(timezone.utc)
    goal = {
        "user_id": user["_id"],
        "name": payload.name.strip(),
        "target_amount": Decimal128(payload.target_amount),
        "saved_amount": Decimal128("0"),
        "currency": payload.currency,
        "target_date": datetime.combine(payload.target_date, time.min, tzinfo=timezone.utc)
        if payload.target_date
        else None,
        "priority": payload.priority,
        "status": "active",
        "created_at": now,
        "updated_at": now,
    }
    goal["_id"] = database.savings_goals.insert_one(goal).inserted_id
    return serialize_document(goal)


@router.post("/savings-goals/{goal_id}/contributions", status_code=status.HTTP_201_CREATED)
def contribute_to_goal(
    goal_id: str,
    payload: ContributionCreate,
    user: dict[str, Any] = Depends(get_current_user),
    database: Database = Depends(get_database),
) -> dict[str, Any]:
    if not ObjectId.is_valid(goal_id):
        raise HTTPException(status_code=404, detail="Savings goal not found.")
    goal = database.savings_goals.find_one(
        {"_id": ObjectId(goal_id), "user_id": user["_id"], "status": "active"}
    )
    if goal is None:
        raise HTTPException(status_code=404, detail="Savings goal not found.")
    contribution = {
        "user_id": user["_id"],
        "goal_id": goal["_id"],
        "amount": Decimal128(payload.amount),
        "note": payload.note,
        "created_at": datetime.now(timezone.utc),
    }
    contribution["_id"] = database.savings_contributions.insert_one(contribution).inserted_id
    current_saved = _goal_contributions(database, user["_id"], goal["_id"])
    if current_saved >= goal["target_amount"].to_decimal():
        database.savings_goals.update_one(
            {"_id": goal["_id"], "user_id": user["_id"]},
            {"$set": {"status": "completed", "updated_at": datetime.now(timezone.utc)}},
        )
    return serialize_document(contribution)


@router.delete("/savings-goals/{goal_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_savings_goal(
    goal_id: str,
    user: dict[str, Any] = Depends(get_current_user),
    database: Database = Depends(get_database),
) -> Response:
    if not ObjectId.is_valid(goal_id):
        raise HTTPException(status_code=404, detail="Savings goal not found.")
    goal_object_id = ObjectId(goal_id)
    deleted = database.savings_goals.delete_one({"_id": goal_object_id, "user_id": user["_id"]})
    if deleted.deleted_count != 1:
        raise HTTPException(status_code=404, detail="Savings goal not found.")
    database.savings_contributions.delete_many({"goal_id": goal_object_id, "user_id": user["_id"]})
    return Response(status_code=status.HTTP_204_NO_CONTENT)


def _trip_spend(database: Database, user_id: ObjectId, trip_id: ObjectId) -> Decimal:
    total = Decimal("0")
    for transaction in database.transactions.find(
        {"user_id": user_id, "trip_id": trip_id, "kind": "expense"},
        {"base_amount": 1},
    ):
        total += transaction["base_amount"].to_decimal()
    return total


def _trip_response(trip: dict[str, Any], database: Database, user_id: ObjectId) -> dict[str, Any]:
    result = serialize_document(trip)
    spent = _trip_spend(database, user_id, trip["_id"])
    result["spent_base_amount"] = str(spent)
    result["remaining_base_amount"] = str(trip["budget_base_amount"].to_decimal() - spent)
    result["base_currency"] = trip["base_currency"]
    return result


def _trip_document(payload: TripCreate, user: dict[str, Any]) -> dict[str, Any]:
    base_currency = user.get("base_currency", "SGD")
    rate = payload.exchange_rate
    if payload.currency == base_currency:
        rate = Decimal("1")
    elif rate is None:
        raise HTTPException(
            status_code=422,
            detail=f"Provide an exchange rate from {payload.currency} to {base_currency}.",
        )
    now = datetime.now(timezone.utc)
    return {
        "user_id": user["_id"],
        "name": payload.name.strip(),
        "destination": payload.destination.strip(),
        "departure_location": payload.departure_location.strip(),
        "start_date": datetime.combine(payload.start_date, time.min, tzinfo=timezone.utc),
        "end_date": datetime.combine(payload.end_date, time.min, tzinfo=timezone.utc),
        "travelers": payload.travelers,
        "planned_budget": Decimal128(payload.planned_budget),
        "currency": payload.currency,
        "exchange_rate": Decimal128(rate),
        "budget_base_amount": Decimal128(
            (payload.planned_budget * rate).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        ),
        "base_currency": base_currency,
        "status": "upcoming",
        "created_at": now,
        "updated_at": now,
    }


@router.get("/trips")
def list_trips(
    user: dict[str, Any] = Depends(get_current_user),
    database: Database = Depends(get_database),
) -> list[dict[str, Any]]:
    return [
        _trip_response(trip, database, user["_id"])
        for trip in database.trips.find({"user_id": user["_id"]}).sort("start_date", DESCENDING)
    ]


@router.post("/trips", status_code=status.HTTP_201_CREATED)
def create_trip(
    payload: TripCreate,
    user: dict[str, Any] = Depends(get_current_user),
    database: Database = Depends(get_database),
) -> dict[str, Any]:
    trip = _trip_document(payload, user)
    trip["_id"] = database.trips.insert_one(trip).inserted_id
    return _trip_response(trip, database, user["_id"])


@router.get("/trips/{trip_id}")
def get_trip(
    trip_id: str,
    user: dict[str, Any] = Depends(get_current_user),
    database: Database = Depends(get_database),
) -> dict[str, Any]:
    if not ObjectId.is_valid(trip_id):
        raise HTTPException(status_code=404, detail="Trip not found.")
    trip = database.trips.find_one({"_id": ObjectId(trip_id), "user_id": user["_id"]})
    if trip is None:
        raise HTTPException(status_code=404, detail="Trip not found.")
    return _trip_response(trip, database, user["_id"])


@router.patch("/trips/{trip_id}")
def update_trip(
    trip_id: str,
    payload: TripUpdate,
    user: dict[str, Any] = Depends(get_current_user),
    database: Database = Depends(get_database),
) -> dict[str, Any]:
    if not ObjectId.is_valid(trip_id):
        raise HTTPException(status_code=404, detail="Trip not found.")
    trip = database.trips.find_one({"_id": ObjectId(trip_id), "user_id": user["_id"]})
    if trip is None:
        raise HTTPException(status_code=404, detail="Trip not found.")
    patch = payload.model_dump(exclude_unset=True)
    if "start_date" in patch and "end_date" not in patch:
        patch["end_date"] = trip["end_date"].date()
    if "end_date" in patch and "start_date" not in patch:
        patch["start_date"] = trip["start_date"].date()
    start = patch.get("start_date", trip["start_date"].date())
    end = patch.get("end_date", trip["end_date"].date())
    if end < start:
        raise HTTPException(status_code=422, detail="Trip end date must be on or after the start date.")
    for key in ("start_date", "end_date"):
        if isinstance(patch.get(key), date):
            patch[key] = datetime.combine(patch[key], time.min, tzinfo=timezone.utc)
    if "planned_budget" in patch:
        patch["planned_budget"] = Decimal128(patch["planned_budget"])
        currency = patch.get("currency", trip["currency"])
        rate = patch.get("exchange_rate", trip["exchange_rate"].to_decimal())
        if currency != user.get("base_currency", "SGD") and "exchange_rate" not in patch and currency != trip["currency"]:
            raise HTTPException(status_code=422, detail="Provide an exchange rate when changing trip currency.")
        if currency == user.get("base_currency", "SGD"):
            rate = Decimal("1")
        patch["exchange_rate"] = Decimal128(rate)
        patch["budget_base_amount"] = Decimal128(
            (patch["planned_budget"].to_decimal() * rate).quantize(
                Decimal("0.01"), rounding=ROUND_HALF_UP
            )
        )
    elif "currency" in patch and patch["currency"] != trip["currency"]:
        raise HTTPException(status_code=422, detail="Update planned_budget with the trip currency.")
    patch["updated_at"] = datetime.now(timezone.utc)
    database.trips.update_one({"_id": trip["_id"], "user_id": user["_id"]}, {"$set": patch})
    updated_trip = database.trips.find_one({"_id": trip["_id"], "user_id": user["_id"]})
    return _trip_response(updated_trip, database, user["_id"])


@router.delete("/trips/{trip_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_trip(
    trip_id: str,
    user: dict[str, Any] = Depends(get_current_user),
    database: Database = Depends(get_database),
) -> Response:
    if not ObjectId.is_valid(trip_id):
        raise HTTPException(status_code=404, detail="Trip not found.")
    trip_object_id = ObjectId(trip_id)
    deleted = database.trips.delete_one({"_id": trip_object_id, "user_id": user["_id"]})
    if deleted.deleted_count != 1:
        raise HTTPException(status_code=404, detail="Trip not found.")
    database.transactions.update_many(
        {"user_id": user["_id"], "trip_id": trip_object_id},
        {"$set": {"trip_id": None, "updated_at": datetime.now(timezone.utc)}},
    )
    database.itineraries.delete_many({"user_id": user["_id"], "trip_id": trip_object_id})
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/trips/{trip_id}/expenses")
def list_trip_expenses(
    trip_id: str,
    user: dict[str, Any] = Depends(get_current_user),
    database: Database = Depends(get_database),
) -> list[dict[str, Any]]:
    if not ObjectId.is_valid(trip_id):
        raise HTTPException(status_code=404, detail="Trip not found.")
    trip = database.trips.find_one({"_id": ObjectId(trip_id), "user_id": user["_id"]})
    if trip is None:
        raise HTTPException(status_code=404, detail="Trip not found.")
    return [
        serialize_document(transaction)
        for transaction in database.transactions.find(
            {"user_id": user["_id"], "trip_id": trip["_id"], "kind": "expense"}
        ).sort("occurred_at", DESCENDING)
    ]


@router.post("/trips/{trip_id}/expenses", status_code=status.HTTP_201_CREATED)
def create_trip_expense(
    trip_id: str,
    payload: TransactionCreate,
    user: dict[str, Any] = Depends(get_current_user),
    database: Database = Depends(get_database),
) -> dict[str, Any]:
    if not ObjectId.is_valid(trip_id):
        raise HTTPException(status_code=404, detail="Trip not found.")
    if payload.kind != "expense":
        raise HTTPException(status_code=422, detail="Trip expense must have kind 'expense'.")
    trip = database.trips.find_one({"_id": ObjectId(trip_id), "user_id": user["_id"]})
    if trip is None:
        raise HTTPException(status_code=404, detail="Trip not found.")
    payload = payload.model_copy(update={"trip_id": trip_id})
    transaction = _trip_transaction_document(payload, user, database)
    transaction["_id"] = database.transactions.insert_one(transaction).inserted_id
    return serialize_document(transaction)


def _trip_transaction_document(
    payload: TransactionCreate, user: dict[str, Any], database: Database
) -> dict[str, Any]:
    return _transaction_document(payload, user, database)
