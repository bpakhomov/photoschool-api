from __future__ import annotations

from datetime import date, datetime
from typing import Annotated

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field

from app.db.base import AccessSource, ApplicationStatus
from app.schemas.common import EmptyStrToNone


def _empty_to_none(value: object) -> object:
    if isinstance(value, str) and value.strip() == "":
        return None
    return value


OptionalDate = Annotated[date | None, BeforeValidator(_empty_to_none)]
OptionalStatus = Annotated[ApplicationStatus | None, BeforeValidator(_empty_to_none)]
OptionalInt = Annotated[int | None, BeforeValidator(_empty_to_none)]


class ApplicationCreateRequest(BaseModel):
    branch_id: int = Field(gt=0)
    age_group_id: int | None = Field(default=None, gt=0)
    age_group: str | None = Field(default=None, min_length=1, max_length=50)
    child_name: str = Field(min_length=1, max_length=150)
    child_age: int = Field(ge=1, le=99)
    parent_name: str = Field(min_length=1, max_length=150)
    parent_phone: str = Field(min_length=5, max_length=32)
    trial_date: date | None = None
    comment: str = Field(default="", max_length=2000)
    status: ApplicationStatus = ApplicationStatus.CONFIRMED
    user_id: int | None = Field(default=None, gt=0)
    applicant_max_id: int | None = None
    applicant_max_chat_id: int | None = None
    applicant_full_name: str | None = Field(default=None, max_length=150)


class ApplicationUpdateRequest(BaseModel):
    branch_id: int = Field(gt=0)
    age_group_id: int | None = Field(default=None, gt=0)
    age_group: str | None = Field(default=None, min_length=1, max_length=50)
    child_name: str = Field(min_length=1, max_length=150)
    child_age: int = Field(ge=1, le=99)
    parent_name: str = Field(min_length=1, max_length=150)
    parent_phone: str = Field(min_length=5, max_length=32)
    trial_date: date | None = None
    comment: str = Field(default="", max_length=2000)
    status: ApplicationStatus = ApplicationStatus.CONFIRMED


class ApplicationStatusPatchRequest(BaseModel):
    status: ApplicationStatus


class ApplicationFilterQuery(BaseModel):
    branch: EmptyStrToNone = None
    age_group: EmptyStrToNone = None
    trial_date: OptionalDate = None
    status: OptionalStatus = None
    max_id: OptionalInt = None
    limit: int = Field(default=50, ge=1, le=500)
    offset: int = Field(default=0, ge=0)


class ApplicationExportQuery(BaseModel):
    branch: EmptyStrToNone = None
    created_from: OptionalDate = None
    created_to: OptionalDate = None
    status: OptionalStatus = None
    age_group: EmptyStrToNone = None
    trial_date: OptionalDate = None


class ApplicationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    branch_id: int
    branch_name: str
    branch_code: str
    user_id: int | None
    status: ApplicationStatus
    age_group_id: int | None
    age_group_name: str
    age_group_code: str
    age_group: str
    child_name: str
    child_age: int
    parent_name: str
    parent_phone: str
    trial_date: date | None
    comment: str
    sheet_exported_at: datetime | None
    is_exported_to_sheets: bool
    created_by_id: int | None
    created_by_login: str | None
    created_by_name: str | None
    updated_by_id: int | None
    created_via: AccessSource
    updated_via: AccessSource | None
    status_changed_by_id: int | None
    status_changed_at: datetime | None
    status_changed_via: AccessSource | None
    created_at: datetime
    updated_at: datetime


class ApplicationListResponse(BaseModel):
    items: list[ApplicationResponse]
    total: int
    limit: int
    offset: int
