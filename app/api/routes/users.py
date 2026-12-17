from __future__ import annotations

from sanic import Blueprint, HTTPResponse, Request, json
from sanic_ext import openapi, validate

from app.api.dependencies import get_session, get_settings, require_bot
from app.schemas.user import MaxUserResponse, MaxUserUpsertRequest
from app.services.manager_service import ManagerService

users_bp = Blueprint("users", url_prefix="/users")


@users_bp.post("/max")
@openapi.tag("MAX Users")
@openapi.summary("Idempotent upsert of a MAX messenger user (MAX bot only)")
@openapi.secured("BotApiKey")
@openapi.body({"application/json": MaxUserUpsertRequest})
@openapi.response(200, {"application/json": MaxUserResponse})
@require_bot
@validate(json=MaxUserUpsertRequest)
async def upsert_max_user(request: Request, body: MaxUserUpsertRequest) -> HTTPResponse:
    service = ManagerService(get_session(request), get_settings(request))
    user = await service.upsert_max_user(body)
    return json(user.model_dump(mode="json"), status=200)


@users_bp.get("/max/<max_id:int>")
@openapi.tag("MAX Users")
@openapi.summary("Get MAX user profile and role by max_id (MAX bot only)")
@openapi.secured("BotApiKey")
@openapi.response(200, {"application/json": MaxUserResponse})
@require_bot
async def get_max_user(request: Request, max_id: int) -> HTTPResponse:
    service = ManagerService(get_session(request), get_settings(request))
    user = await service.get_max_user(max_id)
    return json(user.model_dump(mode="json"), status=200)
