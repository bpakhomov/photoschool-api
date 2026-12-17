from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from app.db.base import ApplicationStatus, RoleName


class MaxBroadcastRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
    format: Literal["markdown", "html", "plain"] = "markdown"
    target_roles: list[RoleName] = Field(default_factory=lambda: [RoleName.USER])
    branch_id: int | None = Field(default=None, gt=0)
    age_group: str | None = Field(default=None, max_length=50)
    status: ApplicationStatus | None = None
    max_chat_ids: list[int] | None = None


class MaxBroadcastStubResponse(BaseModel):
    status: str = "stub_accepted"
    implemented: bool = False
    recipient_count: int
    message_preview: str
    format: str
    filters: dict[str, object]
