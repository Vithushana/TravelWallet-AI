from datetime import datetime, timezone
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

MoneyAmount = Annotated[Decimal, Field(gt=0, max_digits=16, decimal_places=2)]
CurrencyCode = Annotated[str, Field(pattern=r"^[A-Z]{3}$")]
TransactionKind = Literal["income", "expense"]
PaymentMethod = Literal[
    "cash",
    "credit_card",
    "debit_card",
    "bank_transfer",
    "digital_wallet",
    "other",
]


class TransactionCreate(BaseModel):
    kind: TransactionKind
    amount: MoneyAmount
    currency: CurrencyCode
    exchange_rate: Annotated[Decimal, Field(gt=0, max_digits=18, decimal_places=8)] | None = None
    description: Annotated[str, Field(min_length=1, max_length=160)]
    category: Annotated[str, Field(min_length=1, max_length=60)]
    occurred_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    payment_method: PaymentMethod = "other"
    trip_id: Annotated[str, Field(pattern=r"^[0-9a-fA-F]{24}$")] | None = None

    model_config = ConfigDict(extra="forbid")


class TransactionUpdate(BaseModel):
    kind: TransactionKind | None = None
    amount: MoneyAmount | None = None
    currency: CurrencyCode | None = None
    exchange_rate: Annotated[Decimal, Field(gt=0, max_digits=18, decimal_places=8)] | None = None
    description: Annotated[str, Field(min_length=1, max_length=160)] | None = None
    category: Annotated[str, Field(min_length=1, max_length=60)] | None = None
    occurred_at: datetime | None = None
    payment_method: PaymentMethod | None = None
    trip_id: Annotated[str, Field(pattern=r"^[0-9a-fA-F]{24}$")] | None = None

    model_config = ConfigDict(extra="forbid")


class CategoryCreate(BaseModel):
    name: Annotated[str, Field(min_length=1, max_length=60)]
    kind: TransactionKind

    model_config = ConfigDict(extra="forbid")
