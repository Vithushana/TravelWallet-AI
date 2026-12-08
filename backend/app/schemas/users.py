from typing import Annotated

from pydantic import BaseModel, Field

from app.schemas.auth import UserProfileUpdate


class AccountDeleteRequest(BaseModel):
    password: Annotated[str, Field(min_length=1, max_length=128)]


class UserProfileResponse(UserProfileUpdate):
    id: str
    email: str
