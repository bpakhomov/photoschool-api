from __future__ import annotations

from sanic import Blueprint, HTTPResponse, Request, empty, json
from sanic_ext import openapi, validate

from app.api.dependencies import (
    get_auth_context,
    get_session,
    require_manager_or_bot,
    require_master_manager,
)
from app.schemas.age_group import (
    AgeGroupCreateRequest,
    AgeGroupResponse,
    AgeGroupUpdateRequest,
)
from app.services.age_group_service import AgeGroupService

age_groups_bp = Blueprint("age_groups", url_prefix="/age-groups")


@age_groups_bp.get("/")
@openapi.tag("Age Groups")
@openapi.summary("List photoschool age groups")
@openapi.secured("BearerAuth", "BotApiKey")
@openapi.response(200, {"application/json": list[AgeGroupResponse]})
@require_manager_or_bot()
async def list_age_groups(request: Request) -> HTTPResponse:
    raw_active = request.args.get("active_only")
    active_only = isinstance(raw_active, str) and raw_active.lower() in {"1", "true", "yes"}
    service = AgeGroupService(get_session(request))
    items = await service.list_age_groups(active_only=active_only)
    return json([item.model_dump(mode="json") for item in items], status=200)


@age_groups_bp.get("/<age_group_id:int>")
@openapi.tag("Age Groups")
@openapi.summary("Get age group by ID")
@openapi.secured("BearerAuth", "BotApiKey")
@openapi.response(200, {"application/json": AgeGroupResponse})
@require_manager_or_bot()
async def get_age_group(request: Request, age_group_id: int) -> HTTPResponse:
    service = AgeGroupService(get_session(request))
    item = await service.get_age_group(age_group_id)
    return json(item.model_dump(mode="json"), status=200)


@age_groups_bp.post("/")
@openapi.tag("Age Groups")
@openapi.summary("Create age group (master_manager only)")
@openapi.secured("BearerAuth")
@openapi.body({"application/json": AgeGroupCreateRequest})
@openapi.response(201, {"application/json": AgeGroupResponse})
@require_master_manager
@validate(json=AgeGroupCreateRequest)
async def create_age_group(request: Request, body: AgeGroupCreateRequest) -> HTTPResponse:
    auth = get_auth_context(request)
    actor_id = auth.user.id if auth.user is not None else None
    service = AgeGroupService(get_session(request))
    item = await service.create_age_group(body, actor_id=actor_id, source=auth.source)
    return json(item.model_dump(mode="json"), status=201)


@age_groups_bp.put("/<age_group_id:int>")
@openapi.tag("Age Groups")
@openapi.summary("Update age group (master_manager only)")
@openapi.secured("BearerAuth")
@openapi.body({"application/json": AgeGroupUpdateRequest})
@openapi.response(200, {"application/json": AgeGroupResponse})
@require_master_manager
@validate(json=AgeGroupUpdateRequest)
async def update_age_group(
    request: Request,
    age_group_id: int,
    body: AgeGroupUpdateRequest,
) -> HTTPResponse:
    auth = get_auth_context(request)
    actor_id = auth.user.id if auth.user is not None else None
    service = AgeGroupService(get_session(request))
    item = await service.update_age_group(
        age_group_id,
        body,
        actor_id=actor_id,
        source=auth.source,
    )
    return json(item.model_dump(mode="json"), status=200)


@age_groups_bp.delete("/<age_group_id:int>")
@openapi.tag("Age Groups")
@openapi.summary("Delete age group (master_manager only)")
@openapi.secured("BearerAuth")
@require_master_manager
async def delete_age_group(request: Request, age_group_id: int) -> HTTPResponse:
    service = AgeGroupService(get_session(request))
    await service.delete_age_group(age_group_id)
    return empty(status=204)
