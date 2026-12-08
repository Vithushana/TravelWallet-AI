from datetime import date
from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.schemas.transactions import CurrencyCode, MoneyAmount


class TravelPlanRequest(BaseModel):
    departure_location: Annotated[str, Field(min_length=2, max_length=120)]
    destination: Annotated[str, Field(min_length=2, max_length=120)]
    start_date: date
    end_date: date
    travelers: Annotated[int, Field(ge=1, le=50)] = 1
    budget: MoneyAmount
    currency: CurrencyCode
    preferences: Annotated[list[str], Field(max_length=20)] = Field(default_factory=list)
    accommodation_preferences: Annotated[str, Field(max_length=240)] = ""

    model_config = ConfigDict(extra="forbid")

    @model_validator(mode="after")
    def dates_in_order(self):
        if self.end_date < self.start_date:
            raise ValueError("Return date must be on or after departure date.")
        return self


class AssistantQuestion(BaseModel):
    question: Annotated[str, Field(min_length=3, max_length=1000)]

    model_config = ConfigDict(extra="forbid")


class ItinerarySaveRequest(BaseModel):
    content: dict
    generated_by: Annotated[str, Field(min_length=1, max_length=40)] = "gemini"

    model_config = ConfigDict(extra="forbid")
