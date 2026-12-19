from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.db.base import AccessSource


class AgeGroupCreateRequest(BaseModel):
    code: str = Field(min_length=1, max_length=50)
    name: str = Field(min_length=1, max_length=150)
    min_age: int | None = Field(default=None, ge=1, le=99)
    max_age: int | None = Field(default=None, ge=1, le=99)
    description: str | None = None
    is_active: bool = True

    @model_validator(mode="after")
    def validate_age_range(self) -> AgeGroupCreateRequest:
        if self.min_age is not None and self.max_age is not None and self.min_age > self.max_age:
            raise ValueError("min_age must be less than or equal to max_age")
        return self


class AgeGroupUpdateRequest(BaseModel):
    code: str = Field(min_length=1, max_length=50)
    name: str = Field(min_length=1, max_length=150)
    min_age: int | None = Field(default=None, ge=1, le=99)
    max_age: int | None = Field(default=None, ge=1, le=99)
    description: str | None = None
    is_active: bool = True

    @model_validator(mode="after")
    def validate_age_range(self) -> AgeGroupUpdateRequest:
        if self.min_age is not None and self.max_age is not None and self.min_age > self.max_age:
            raise ValueError("min_age must be less than or equal to max_age")
        return self


class AgeGroupResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    code: str
    name: str
    min_age: int | None
    max_age: int | None
    description: str | None
    is_active: bool
    created_by_id: int | None
    updated_by_id: int | None
    created_via: AccessSource
    updated_via: AccessSource | None
    created_at: datetime
    updated_at: datetime
