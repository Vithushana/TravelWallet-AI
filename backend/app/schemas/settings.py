from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.transactions import CurrencyCode


class UserSettingsUpdate(BaseModel):
    preferred_currency: CurrencyCode | None = None
    theme: Literal["light", "dark", "system"] | None = None
    notifications_enabled: bool | None = None
    budget_alerts_enabled: bool | None = None
    trip_reminders_enabled: bool | None = None

    model_config = ConfigDict(extra="forbid")


class ItinerarySaveRequest(BaseModel):
    content: dict
    generated_by: Annotated[str, Field(min_length=1, max_length=40)] = "gemini"

    model_config = ConfigDict(extra="forbid")
