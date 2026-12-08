from datetime import date
from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.schemas.transactions import CurrencyCode, MoneyAmount


class BudgetCreate(BaseModel):
    name: Annotated[str, Field(min_length=1, max_length=80)]
    month: Annotated[str, Field(pattern=r"^\d{4}-(0[1-9]|1[0-2])$")]
    limit_amount: MoneyAmount
    category: Annotated[str, Field(min_length=1, max_length=60)] | None = None

    model_config = ConfigDict(extra="forbid")


class BudgetUpdate(BaseModel):
    name: Annotated[str, Field(min_length=1, max_length=80)] | None = None
    month: Annotated[str, Field(pattern=r"^\d{4}-(0[1-9]|1[0-2])$")] | None = None
    limit_amount: MoneyAmount | None = None
    category: Annotated[str, Field(min_length=1, max_length=60)] | None = None

    model_config = ConfigDict(extra="forbid")


class SavingsGoalCreate(BaseModel):
    name: Annotated[str, Field(min_length=1, max_length=100)]
    target_amount: MoneyAmount
    currency: CurrencyCode
    target_date: date | None = None
    priority: Annotated[str, Field(pattern=r"^(low|medium|high)$")] = "medium"

    model_config = ConfigDict(extra="forbid")


class ContributionCreate(BaseModel):
    amount: MoneyAmount
    note: Annotated[str, Field(max_length=160)] = ""

    model_config = ConfigDict(extra="forbid")


class TripCreate(BaseModel):
    name: Annotated[str, Field(min_length=1, max_length=100)]
    destination: Annotated[str, Field(min_length=1, max_length=120)]
    departure_location: Annotated[str, Field(min_length=1, max_length=120)]
    start_date: date
    end_date: date
    travelers: Annotated[int, Field(ge=1, le=50)] = 1
    planned_budget: MoneyAmount
    currency: CurrencyCode
    exchange_rate: Annotated[Decimal, Field(gt=0, max_digits=18, decimal_places=8)] | None = None

    model_config = ConfigDict(extra="forbid")

    @model_validator(mode="after")
    def valid_dates(self):
        if self.end_date < self.start_date:
            raise ValueError("Trip end date must be on or after the start date.")
        return self


class TripUpdate(BaseModel):
    name: Annotated[str, Field(min_length=1, max_length=100)] | None = None
    destination: Annotated[str, Field(min_length=1, max_length=120)] | None = None
    departure_location: Annotated[str, Field(min_length=1, max_length=120)] | None = None
    start_date: date | None = None
    end_date: date | None = None
    travelers: Annotated[int, Field(ge=1, le=50)] | None = None
    planned_budget: MoneyAmount | None = None
    currency: CurrencyCode | None = None
    exchange_rate: Annotated[Decimal, Field(gt=0, max_digits=18, decimal_places=8)] | None = None
    status: Annotated[str, Field(pattern=r"^(draft|planning|upcoming|ongoing|completed|cancelled)$")] | None = None

    model_config = ConfigDict(extra="forbid")
