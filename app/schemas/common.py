from __future__ import annotations

from typing import Annotated

from pydantic import BaseModel, BeforeValidator, Field


def _empty_str_to_none(value: object) -> object:
    if isinstance(value, str) and value.strip() == "":
        return None
    return value


EmptyStrToNone = Annotated[str | None, BeforeValidator(_empty_str_to_none)]


class PaginationQuery(BaseModel):
    limit: int = Field(default=50, ge=1, le=500)
    offset: int = Field(default=0, ge=0)
