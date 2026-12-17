from __future__ import annotations

from sanic import Blueprint, HTTPResponse, Request, empty, json
from sanic_ext import openapi, validate

from app.api.dependencies import (
    get_auth_context,
    get_session,
    get_settings,
    require_bot,
    require_manager,
    require_master_manager,
)
from app.schemas.manager import (
    LinkMaxRequest,
    ManagerCreateRequest,
    ManagerResponse,
    ManagerUpdateRequest,
    MaxLinkTokenResponse,
    MaxRecipientResponse,
)
from app.services.manager_service import ManagerService

managers_bp = Blueprint("managers", url_prefix="/managers")


@managers_bp.get("/max-recipients")
@openapi.tag("Managers")
@openapi.summary("List active managers with linked MAX accounts (for MAX bot)")
@openapi.secured("BotApiKey")
@openapi.response(200, {"application/json": list[MaxRecipientResponse]})
@require_bot
async def list_max_recipients(request: Request) -> HTTPResponse:
    service = ManagerService(get_session(request), get_settings(request))
    recipients = await service.list_max_recipients()
    return json([item.model_dump(mode="json") for item in recipients], status=200)


@managers_bp.post("/link-max")
@openapi.tag("Managers")
@openapi.summary("Bind MAX account to manager using one-time code (MAX bot only)")
@openapi.secured("BotApiKey")
@openapi.body({"application/json": LinkMaxRequest})
@openapi.response(200, {"application/json": ManagerResponse})
@require_bot
@validate(json=LinkMaxRequest)
async def link_max_account(request: Request, body: LinkMaxRequest) -> HTTPResponse:
    service = ManagerService(get_session(request), get_settings(request))
    manager = await service.link_max_account(body)
    return json(manager.model_dump(mode="json"), status=200)


@managers_bp.post("/me/max-link-token")
@openapi.tag("Managers")
@openapi.summary("Generate one-time MAX link token for current manager")
@openapi.secured("BearerAuth")
@openapi.response(201, {"application/json": MaxLinkTokenResponse})
@require_manager
async def create_own_max_link_token(request: Request) -> HTTPResponse:
    auth = get_auth_context(request)
    assert auth.user is not None
    service = ManagerService(get_session(request), get_settings(request))
    token = await service.create_max_link_token(
        target_manager_id=auth.user.id,
        created_by_id=auth.user.id,
    )
    return json(token.model_dump(mode="json"), status=201)


@managers_bp.delete("/me/max-link")
@openapi.tag("Managers")
@openapi.summary("Unlink MAX account from current manager")
@openapi.secured("BearerAuth")
@openapi.response(200, {"application/json": ManagerResponse})
@require_manager
async def unlink_own_max(request: Request) -> HTTPResponse:
    auth = get_auth_context(request)
    assert auth.user is not None
    service = ManagerService(get_session(request), get_settings(request))
    manager = await service.unlink_max_account(auth.user.id)
    return json(manager.model_dump(mode="json"), status=200)


@managers_bp.get("/")
@openapi.tag("Managers")
@openapi.summary("List all managers (master_manager only)")
@openapi.secured("BearerAuth")
@openapi.response(200, {"application/json": list[ManagerResponse]})
@require_master_manager
async def list_managers(request: Request) -> HTTPResponse:
    service = ManagerService(get_session(request), get_settings(request))
    managers = await service.list_managers()
    return json([item.model_dump(mode="json") for item in managers], status=200)


@managers_bp.post("/")
@openapi.tag("Managers")
@openapi.summary("Create a manager account (master_manager only)")
@openapi.secured("BearerAuth")
@openapi.body({"application/json": ManagerCreateRequest})
@openapi.response(201, {"application/json": ManagerResponse})
@require_master_manager
@validate(json=ManagerCreateRequest)
async def create_manager(request: Request, body: ManagerCreateRequest) -> HTTPResponse:
    service = ManagerService(get_session(request), get_settings(request))
    manager = await service.create_manager(body)
    return json(manager.model_dump(mode="json"), status=201)


@managers_bp.get("/<manager_id:int>")
@openapi.tag("Managers")
@openapi.summary("Get manager details (master_manager only)")
@openapi.secured("BearerAuth")
@openapi.response(200, {"application/json": ManagerResponse})
@require_master_manager
async def get_manager(request: Request, manager_id: int) -> HTTPResponse:
    service = ManagerService(get_session(request), get_settings(request))
    manager = await service.get_manager(manager_id)
    return json(manager.model_dump(mode="json"), status=200)


@managers_bp.put("/<manager_id:int>")
@openapi.tag("Managers")
@openapi.summary("Update manager account (master_manager only)")
@openapi.secured("BearerAuth")
@openapi.body({"application/json": ManagerUpdateRequest})
@openapi.response(200, {"application/json": ManagerResponse})
@require_master_manager
@validate(json=ManagerUpdateRequest)
async def update_manager(
    request: Request,
    manager_id: int,
    body: ManagerUpdateRequest,
) -> HTTPResponse:
    auth = get_auth_context(request)
    assert auth.user is not None
    service = ManagerService(get_session(request), get_settings(request))
    manager = await service.update_manager(manager_id, body, actor_id=auth.user.id)
    return json(manager.model_dump(mode="json"), status=200)


@managers_bp.delete("/<manager_id:int>")
@openapi.tag("Managers")
@openapi.summary("Delete manager account (master_manager only)")
@openapi.secured("BearerAuth")
@require_master_manager
async def delete_manager(request: Request, manager_id: int) -> HTTPResponse:
    auth = get_auth_context(request)
    assert auth.user is not None
    service = ManagerService(get_session(request), get_settings(request))
    await service.delete_manager(manager_id, actor_id=auth.user.id)
    return empty(status=204)


@managers_bp.post("/<manager_id:int>/max-link-token")
@openapi.tag("Managers")
@openapi.summary("Generate one-time MAX link token for a manager (master_manager only)")
@openapi.secured("BearerAuth")
@openapi.response(201, {"application/json": MaxLinkTokenResponse})
@require_master_manager
async def create_manager_max_link_token(request: Request, manager_id: int) -> HTTPResponse:
    auth = get_auth_context(request)
    assert auth.user is not None
    service = ManagerService(get_session(request), get_settings(request))
    token = await service.create_max_link_token(
        target_manager_id=manager_id,
        created_by_id=auth.user.id,
    )
    return json(token.model_dump(mode="json"), status=201)


@managers_bp.delete("/<manager_id:int>/max-link")
@openapi.tag("Managers")
@openapi.summary("Unlink MAX account from a manager (master_manager only)")
@openapi.secured("BearerAuth")
@openapi.response(200, {"application/json": ManagerResponse})
@require_master_manager
async def unlink_manager_max(request: Request, manager_id: int) -> HTTPResponse:
    service = ManagerService(get_session(request), get_settings(request))
    manager = await service.unlink_max_account(manager_id)
    return json(manager.model_dump(mode="json"), status=200)
