import csv
import io
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response, StreamingResponse
from pymongo.database import Database
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas

from app.database.mongo import get_database
from app.utils.security import get_current_user

router = APIRouter(prefix="/reports", tags=["reports"])


def _year_range(year: int) -> tuple[datetime, datetime]:
    return (
        datetime(year, 1, 1, tzinfo=timezone.utc),
        datetime(year + 1, 1, 1, tzinfo=timezone.utc),
    )


def build_report(year: int, user: dict[str, Any], database: Database) -> dict[str, Any]:
    start, end = _year_range(year)
    totals: dict[str, dict[str, Decimal]] = {
        f"{year}-{month:02d}": {"income": Decimal("0"), "expense": Decimal("0")}
        for month in range(1, 13)
    }
    categories: dict[str, Decimal] = {}
    transactions = database.transactions.find(
        {"user_id": user["_id"], "occurred_at": {"$gte": start, "$lt": end}}
    ).sort("occurred_at", 1)
    for transaction in transactions:
        amount = transaction["base_amount"].to_decimal()
        month = transaction["occurred_at"].strftime("%Y-%m")
        totals[month][transaction["kind"]] += amount
        if transaction["kind"] == "expense":
            category = transaction["category"]
            categories[category] = categories.get(category, Decimal("0")) + amount
    return {
        "year": year,
        "currency": user.get("base_currency", "SGD"),
        "monthly": [
            {
                "month": month,
                "income": str(value["income"]),
                "expenses": str(value["expense"]),
                "net": str(value["income"] - value["expense"]),
            }
            for month, value in totals.items()
        ],
        "category_spending": [
            {"category": category, "amount": str(amount)}
            for category, amount in sorted(categories.items(), key=lambda item: item[1], reverse=True)
        ],
    }


@router.get("/summary")
def report_summary(
    year: int = Query(default_factory=lambda: datetime.now(timezone.utc).year, ge=2000, le=2100),
    user: dict[str, Any] = Depends(get_current_user),
    database: Database = Depends(get_database),
) -> dict[str, Any]:
    return build_report(year, user, database)


def _csv_safe(value: Any) -> str:
    text = str(value)
    return f"'{text}" if text.startswith(("=", "+", "-", "@", "\t", "\r")) else text


@router.get("/transactions.csv")
def transactions_csv(
    year: int = Query(default_factory=lambda: datetime.now(timezone.utc).year, ge=2000, le=2100),
    user: dict[str, Any] = Depends(get_current_user),
    database: Database = Depends(get_database),
) -> StreamingResponse:
    start, end = _year_range(year)
    output = io.StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(["Date", "Type", "Description", "Category", "Amount", "Currency", "Base amount"])
    cursor = database.transactions.find(
        {"user_id": user["_id"], "occurred_at": {"$gte": start, "$lt": end}}
    ).sort("occurred_at", 1)
    for item in cursor:
        writer.writerow(
            [
                _csv_safe(item["occurred_at"].isoformat()),
                _csv_safe(item["kind"]),
                _csv_safe(item["description"]),
                _csv_safe(item["category"]),
                _csv_safe(item["amount"].to_decimal()),
                _csv_safe(item["currency"]),
                _csv_safe(item["base_amount"].to_decimal()),
            ]
        )
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="travelwallet-transactions-{year}.csv"'},
    )


@router.get("/summary.pdf")
def report_pdf(
    year: int = Query(default_factory=lambda: datetime.now(timezone.utc).year, ge=2000, le=2100),
    user: dict[str, Any] = Depends(get_current_user),
    database: Database = Depends(get_database),
) -> Response:
    report = build_report(year, user, database)
    output = io.BytesIO()
    pdf = canvas.Canvas(output, pagesize=letter)
    pdf.setTitle(f"TravelWallet financial report {year}")
    pdf.setFont("Helvetica-Bold", 18)
    pdf.drawString(48, 748, f"TravelWallet AI - Financial Report {year}")
    pdf.setFont("Helvetica", 10)
    pdf.drawString(48, 728, f"Account: {user['email']} | Currency: {report['currency']}")
    y = 696
    pdf.setFont("Helvetica-Bold", 11)
    pdf.drawString(48, y, "Month")
    pdf.drawString(160, y, "Income")
    pdf.drawString(280, y, "Expenses")
    pdf.drawString(410, y, "Net")
    pdf.setFont("Helvetica", 10)
    for row in report["monthly"]:
        y -= 18
        pdf.drawString(48, y, row["month"])
        pdf.drawString(160, y, row["income"])
        pdf.drawString(280, y, row["expenses"])
        pdf.drawString(410, y, row["net"])
        if y < 72:
            pdf.showPage()
            y = 748
            pdf.setFont("Helvetica", 10)
    pdf.save()
    return Response(
        content=output.getvalue(),
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="travelwallet-report-{year}.pdf"'},
    )
