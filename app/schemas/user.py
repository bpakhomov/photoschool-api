from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class MaxUserUpsertRequest(BaseModel):
    max_id: int
    max_chat_id: int
    full_name: str | None = Field(default=None, max_length=150)


class MaxUserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    role: str
    full_name: str | None
    max_id: int | None
    max_chat_id: int | None
    is_active: bool
    created_at: datetime
    updated_at: datetime
