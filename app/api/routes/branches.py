from __future__ import annotations

from sanic import Blueprint, HTTPResponse, Request, empty, json
from sanic_ext import openapi, validate

from app.api.dependencies import (
    get_auth_context,
    get_session,
    require_manager_or_bot,
    require_master_manager,
)
from app.schemas.branch import BranchCreateRequest, BranchResponse, BranchUpdateRequest
from app.services.branch_service import BranchService

branches_bp = Blueprint("branches", url_prefix="/branches")


@branches_bp.get("/")
@openapi.tag("Branches")
@openapi.summary("List photoschool branches")
@openapi.secured("BearerAuth", "BotApiKey")
@openapi.response(200, {"application/json": list[BranchResponse]})
@require_manager_or_bot()
async def list_branches(request: Request) -> HTTPResponse:
    raw_active = request.args.get("active_only")
    active_only = isinstance(raw_active, str) and raw_active.lower() in {"1", "true", "yes"}
    service = BranchService(get_session(request))
    branches = await service.list_branches(active_only=active_only)
    return json([item.model_dump(mode="json") for item in branches], status=200)


@branches_bp.get("/<branch_id:int>")
@openapi.tag("Branches")
@openapi.summary("Get branch by ID")
@openapi.secured("BearerAuth", "BotApiKey")
@openapi.response(200, {"application/json": BranchResponse})
@require_manager_or_bot()
async def get_branch(request: Request, branch_id: int) -> HTTPResponse:
    service = BranchService(get_session(request))
    branch = await service.get_branch(branch_id)
    return json(branch.model_dump(mode="json"), status=200)


@branches_bp.post("/")
@openapi.tag("Branches")
@openapi.summary("Create branch (master_manager only)")
@openapi.secured("BearerAuth")
@openapi.body({"application/json": BranchCreateRequest})
@openapi.response(201, {"application/json": BranchResponse})
@require_master_manager
@validate(json=BranchCreateRequest)
async def create_branch(request: Request, body: BranchCreateRequest) -> HTTPResponse:
    auth = get_auth_context(request)
    actor_id = auth.user.id if auth.user is not None else None
    service = BranchService(get_session(request))
    branch = await service.create_branch(body, actor_id=actor_id, source=auth.source)
    return json(branch.model_dump(mode="json"), status=201)


@branches_bp.put("/<branch_id:int>")
@openapi.tag("Branches")
@openapi.summary("Update branch (master_manager only)")
@openapi.secured("BearerAuth")
@openapi.body({"application/json": BranchUpdateRequest})
@openapi.response(200, {"application/json": BranchResponse})
@require_master_manager
@validate(json=BranchUpdateRequest)
async def update_branch(
    request: Request,
    branch_id: int,
    body: BranchUpdateRequest,
) -> HTTPResponse:
    auth = get_auth_context(request)
    actor_id = auth.user.id if auth.user is not None else None
    service = BranchService(get_session(request))
    branch = await service.update_branch(branch_id, body, actor_id=actor_id, source=auth.source)
    return json(branch.model_dump(mode="json"), status=200)


@branches_bp.delete("/<branch_id:int>")
@openapi.tag("Branches")
@openapi.summary("Delete branch (master_manager only)")
@openapi.secured("BearerAuth")
@require_master_manager
async def delete_branch(request: Request, branch_id: int) -> HTTPResponse:
    service = BranchService(get_session(request))
    await service.delete_branch(branch_id)
    return empty(status=204)
