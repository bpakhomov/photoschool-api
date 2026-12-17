from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class ManagerCreateRequest(BaseModel):
    login: str = Field(min_length=3, max_length=64, pattern=r"^[a-zA-Z0-9._-]+$")
    password: str = Field(min_length=8, max_length=128)
    full_name: str | None = Field(default=None, max_length=150)
    role: Literal["manager", "master_manager"] = "manager"


class ManagerUpdateRequest(BaseModel):
    full_name: str | None = Field(default=None, max_length=150)
    password: str | None = Field(default=None, min_length=8, max_length=128)
    is_active: bool | None = None
    role: Literal["manager", "master_manager"] | None = None


class ManagerResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    login: str | None
    full_name: str | None
    role: str
    max_id: int | None
    max_chat_id: int | None
    max_linked: bool
    is_active: bool
    created_at: datetime
    updated_at: datetime


class MaxRecipientResponse(BaseModel):
    id: int
    full_name: str | None
    role: str
    max_id: int
    max_chat_id: int


class MaxLinkTokenResponse(BaseModel):
    code: str
    deep_link_payload: str
    expires_at: datetime


class LinkMaxRequest(BaseModel):
    code: str = Field(min_length=8, max_length=128)
    max_id: int
    max_chat_id: int
