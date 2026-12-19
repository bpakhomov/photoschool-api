from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.db.base import AccessSource


class BranchCreateRequest(BaseModel):
    code: str = Field(min_length=1, max_length=50)
    name: str = Field(min_length=1, max_length=150)
    sheet_name: str = Field(min_length=1, max_length=150)
    address: str | None = Field(default=None, max_length=300)
    phone: str | None = Field(default=None, max_length=32)
    description: str | None = None
    is_active: bool = True


class BranchUpdateRequest(BaseModel):
    code: str = Field(min_length=1, max_length=50)
    name: str = Field(min_length=1, max_length=150)
    sheet_name: str = Field(min_length=1, max_length=150)
    address: str | None = Field(default=None, max_length=300)
    phone: str | None = Field(default=None, max_length=32)
    description: str | None = None
    is_active: bool = True


class BranchResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    code: str
    name: str
    sheet_name: str
    address: str | None
    phone: str | None
    description: str | None
    is_active: bool
    created_by_id: int | None
    updated_by_id: int | None
    created_via: AccessSource
    updated_via: AccessSource | None
    created_at: datetime
    updated_at: datetime
