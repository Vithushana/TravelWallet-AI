import re
from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from typing import Any

from bson import ObjectId
from bson.decimal128 import Decimal128
from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from pymongo import DESCENDING
from pymongo.database import Database

from app.database.mongo import get_database
from app.models.serialization import serialize_document
from app.schemas.transactions import CategoryCreate, TransactionCreate, TransactionUpdate
from app.utils.security import get_current_user

router = APIRouter(tags=["transactions", "categories", "dashboard"])
CENT = Decimal("0.01")


def _transaction_document(
    payload: TransactionCreate,
    user: dict[str, Any],
    database: Database,
) -> dict[str, Any]:
    if not database.categories.find_one(
        {"user_id": user["_id"], "name": payload.category, "kind": payload.kind}
    ):
        raise HTTPException(status_code=422, detail="Choose a category belonging to this account and transaction type.")

    trip_id = ObjectId(payload.trip_id) if payload.trip_id else None
    if trip_id and (
        payload.kind != "expense"
        or database.trips.find_one({"_id": trip_id, "user_id": user["_id"]}) is None
    ):
        raise HTTPException(status_code=404, detail="Trip not found for this account.")

    base_currency = user.get("base_currency", "SGD")
    exchange_rate = payload.exchange_rate
    if payload.currency == base_currency:
        exchange_rate = Decimal("1")
    elif exchange_rate is None:
        raise HTTPException(
            status_code=422,
            detail=f"Provide an exchange rate to convert {payload.currency} to {base_currency}.",
        )

    occurred_at = payload.occurred_at
    if occurred_at.tzinfo is None:
        occurred_at = occurred_at.replace(tzinfo=timezone.utc)
    base_amount = (payload.amount * exchange_rate).quantize(CENT, rounding=ROUND_HALF_UP)
    now = datetime.now(timezone.utc)
    return {
        "user_id": user["_id"],
        "kind": payload.kind,
        "amount": Decimal128(payload.amount),
        "currency": payload.currency,
        "exchange_rate": Decimal128(exchange_rate),
        "base_amount": Decimal128(base_amount),
        "base_currency": base_currency,
        "description": payload.description.strip(),
        "category": payload.category,
        "occurred_at": occurred_at.astimezone(timezone.utc),
        "payment_method": payload.payment_method,
        "trip_id": trip_id,
        "receipt_id": None,
        "created_at": now,
        "updated_at": now,
    }


@router.get("/transactions")
def list_transactions(
    kind: str | None = Query(default=None, pattern="^(income|expense)$"),
    search: str | None = Query(default=None, max_length=100),
    from_date: datetime | None = None,
    to_date: datetime | None = None,
    page: int = Query(default=1, ge=1),
    per_page: int = Query(default=20, ge=1, le=100),
    user: dict[str, Any] = Depends(get_current_user),
    database: Database = Depends(get_database),
) -> dict[str, Any]:
    if from_date and to_date and from_date > to_date:
        raise HTTPException(status_code=422, detail="from_date must be earlier than to_date.")
    query: dict[str, Any] = {"user_id": user["_id"]}
    if kind:
        query["kind"] = kind
    if search:
        query["description"] = {"$regex": re.escape(search.strip()), "$options": "i"}
    if from_date or to_date:
        query["occurred_at"] = {}
        if from_date:
            query["occurred_at"]["$gte"] = from_date
        if to_date:
            query["occurred_at"]["$lte"] = to_date
    cursor = (
        database.transactions.find(query)
        .sort("occurred_at", DESCENDING)
        .skip((page - 1) * per_page)
        .limit(per_page)
    )
    return {
        "items": [serialize_document(item) for item in cursor],
        "page": page,
        "per_page": per_page,
        "total": database.transactions.count_documents(query),
    }


@router.post("/transactions", status_code=status.HTTP_201_CREATED)
def create_transaction(
    payload: TransactionCreate,
    user: dict[str, Any] = Depends(get_current_user),
    database: Database = Depends(get_database),
) -> dict[str, Any]:
    document = _transaction_document(payload, user, database)
    result = database.transactions.insert_one(document)
    document["_id"] = result.inserted_id
    return serialize_document(document)


@router.patch("/transactions/{transaction_id}")
def update_transaction(
    transaction_id: str,
    payload: TransactionUpdate,
    user: dict[str, Any] = Depends(get_current_user),
    database: Database = Depends(get_database),
) -> dict[str, Any]:
    if not ObjectId.is_valid(transaction_id):
        raise HTTPException(status_code=404, detail="Transaction not found.")
    existing = database.transactions.find_one(
        {"_id": ObjectId(transaction_id), "user_id": user["_id"]}
    )
    if existing is None:
        raise HTTPException(status_code=404, detail="Transaction not found.")

    current: dict[str, Any] = {
        "kind": existing["kind"],
        "amount": existing["amount"].to_decimal(),
        "currency": existing["currency"],
        "exchange_rate": existing["exchange_rate"].to_decimal(),
        "description": existing["description"],
        "category": existing["category"],
        "occurred_at": existing["occurred_at"],
        "payment_method": existing["payment_method"],
        "trip_id": str(existing["trip_id"]) if existing.get("trip_id") else None,
    }
    for key, value in payload.model_dump(exclude_unset=True).items():
        current[key] = value
    document = _transaction_document(TransactionCreate(**current), user, database)
    document["updated_at"] = datetime.now(timezone.utc)
    database.transactions.update_one(
        {"_id": existing["_id"], "user_id": user["_id"]},
        {"$set": document},
    )
    updated = database.transactions.find_one({"_id": existing["_id"], "user_id": user["_id"]})
    return serialize_document(updated)


@router.delete("/transactions/{transaction_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_transaction(
    transaction_id: str,
    user: dict[str, Any] = Depends(get_current_user),
    database: Database = Depends(get_database),
) -> Response:
    if not ObjectId.is_valid(transaction_id):
        raise HTTPException(status_code=404, detail="Transaction not found.")
    result = database.transactions.delete_one(
        {"_id": ObjectId(transaction_id), "user_id": user["_id"]}
    )
    if result.deleted_count != 1:
        raise HTTPException(status_code=404, detail="Transaction not found.")
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/categories")
def list_categories(
    user: dict[str, Any] = Depends(get_current_user),
    database: Database = Depends(get_database),
) -> list[dict[str, Any]]:
    cursor = database.categories.find({"user_id": user["_id"]}).sort([("kind", 1), ("name", 1)])
    return [serialize_document(item) for item in cursor]


@router.post("/categories", status_code=status.HTTP_201_CREATED)
def create_category(
    payload: CategoryCreate,
    user: dict[str, Any] = Depends(get_current_user),
    database: Database = Depends(get_database),
) -> dict[str, Any]:
    name = " ".join(payload.name.split())
    if database.categories.find_one(
        {"user_id": user["_id"], "name": name, "kind": payload.kind}
    ):
        raise HTTPException(status_code=409, detail="This category already exists.")
    document = {
        "user_id": user["_id"],
        "name": name,
        "kind": payload.kind,
        "is_default": False,
        "created_at": datetime.now(timezone.utc),
        "updated_at": datetime.now(timezone.utc),
    }
    document["_id"] = database.categories.insert_one(document).inserted_id
    return serialize_document(document)


@router.delete("/categories/{category_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_category(
    category_id: str,
    user: dict[str, Any] = Depends(get_current_user),
    database: Database = Depends(get_database),
) -> Response:
    if not ObjectId.is_valid(category_id):
        raise HTTPException(status_code=404, detail="Category not found.")
    category = database.categories.find_one(
        {"_id": ObjectId(category_id), "user_id": user["_id"]}
    )
    if category is None:
        raise HTTPException(status_code=404, detail="Category not found.")
    if category.get("is_default"):
        raise HTTPException(status_code=409, detail="Default categories cannot be deleted.")
    if database.transactions.find_one(
        {"user_id": user["_id"], "category": category["name"], "kind": category["kind"]}
    ):
        raise HTTPException(status_code=409, detail="This category is used by existing transactions.")
    database.categories.delete_one({"_id": category["_id"], "user_id": user["_id"]})
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/dashboard/summary")
def dashboard_summary(
    month: str | None = Query(default=None, pattern=r"^\d{4}-\d{2}$"),
    user: dict[str, Any] = Depends(get_current_user),
    database: Database = Depends(get_database),
) -> dict[str, Any]:
    now = datetime.now(timezone.utc)
    if month:
        try:
            year, month_number = (int(part) for part in month.split("-"))
            start = datetime(year, month_number, 1, tzinfo=timezone.utc)
        except ValueError as error:
            raise HTTPException(status_code=422, detail="month must be a valid YYYY-MM date.") from error
    else:
        start = datetime(now.year, now.month, 1, tzinfo=timezone.utc)
    end = datetime(start.year + (start.month == 12), start.month % 12 + 1, 1, tzinfo=timezone.utc)

    transactions = list(
        database.transactions.find(
            {"user_id": user["_id"], "occurred_at": {"$gte": start, "$lt": end}}
        )
    )
    income = Decimal("0")
    expenses = Decimal("0")
    category_totals: dict[str, Decimal] = {}
    for transaction in transactions:
        amount = transaction["base_amount"].to_decimal()
        if transaction["kind"] == "income":
            income += amount
        else:
            expenses += amount
            category = transaction["category"]
            category_totals[category] = category_totals.get(category, Decimal("0")) + amount
    overall_income = Decimal("0")
    overall_expenses = Decimal("0")
    for transaction in database.transactions.find({"user_id": user["_id"]}, {"kind": 1, "base_amount": 1}):
        if transaction["kind"] == "income":
            overall_income += transaction["base_amount"].to_decimal()
        else:
            overall_expenses += transaction["base_amount"].to_decimal()
    recent = (
        database.transactions.find({"user_id": user["_id"]})
        .sort("occurred_at", DESCENDING)
        .limit(5)
    )
    month_index = now.year * 12 + now.month - 1
    history_months: dict[str, dict[str, Decimal]] = {}
    for offset in range(6, -1, -1):
        index = month_index - offset
        year, month_number = divmod(index, 12)
        month_number += 1
        key = f"{year:04d}-{month_number:02d}"
        history_months[key] = {"income": Decimal("0"), "expense": Decimal("0")}
    history_start_year, history_start_month = (
        (month_index - 6) // 12,
        (month_index - 6) % 12 + 1,
    )
    history_start = datetime(history_start_year, history_start_month, 1, tzinfo=timezone.utc)
    for transaction in database.transactions.find(
        {"user_id": user["_id"], "occurred_at": {"$gte": history_start, "$lt": end}},
        {"kind": 1, "base_amount": 1, "occurred_at": 1},
    ):
        key = transaction["occurred_at"].strftime("%Y-%m")
        history_months[key][transaction["kind"]] += transaction["base_amount"].to_decimal()
    return {
        "currency": user.get("base_currency", "SGD"),
        "month": start.strftime("%Y-%m"),
        "balance": str(overall_income - overall_expenses),
        "monthly_income": str(income),
        "monthly_expenses": str(expenses),
        "net_savings": str(income - expenses),
        "category_spending": [
            {"category": category, "amount": str(amount)}
            for category, amount in sorted(category_totals.items(), key=lambda item: item[1], reverse=True)
        ],
        "monthly_history": [
            {"month": month, "income": str(value["income"]), "expense": str(value["expense"])}
            for month, value in history_months.items()
        ],
        "recent_transactions": [serialize_document(item) for item in recent],
    }
