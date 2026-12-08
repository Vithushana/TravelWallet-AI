from datetime import datetime
from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.transactions import CurrencyCode, PaymentMethod


class ReceiptConfirmRequest(BaseModel):
    merchant: Annotated[str, Field(min_length=1, max_length=120)]
    occurred_at: datetime
    amount: Annotated[Decimal, Field(gt=0, max_digits=16, decimal_places=2)]
    currency: CurrencyCode
    category: Annotated[str, Field(min_length=1, max_length=60)]
    payment_method: PaymentMethod = "other"
    exchange_rate: Annotated[Decimal, Field(gt=0, max_digits=18, decimal_places=8)] | None = None

    model_config = ConfigDict(extra="forbid")
