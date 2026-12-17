from __future__ import annotations

from datetime import UTC, datetime

from sanic import Blueprint, HTTPResponse, Request, empty, json, raw
from sanic_ext import openapi, validate

from app.api.dependencies import (
    get_auth_context,
    get_session,
    require_manager,
    require_manager_or_bot,
)
from app.schemas.application import (
    ApplicationCreateRequest,
    ApplicationExportQuery,
    ApplicationFilterQuery,
    ApplicationListResponse,
    ApplicationResponse,
    ApplicationStatusPatchRequest,
    ApplicationUpdateRequest,
)
from app.services.application_service import ApplicationService
from app.services.export_service import ExportService

applications_bp = Blueprint("applications", url_prefix="/applications")

XLSX_CONTENT_TYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


@applications_bp.get("/export")
@openapi.tag("Applications")
@openapi.summary("Export filtered applications to Excel (.xlsx)")
@openapi.secured("BearerAuth")
@require_manager
@validate(query=ApplicationExportQuery)
async def export_applications(
    request: Request,
    query: ApplicationExportQuery,
) -> HTTPResponse:
    service = ExportService(get_session(request))
    content = await service.export_applications_xlsx(query)
    filename = f"applications_{datetime.now(UTC).strftime('%Y-%m-%d')}.xlsx"
    return raw(
        content,
        status=200,
        content_type=XLSX_CONTENT_TYPE,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@applications_bp.get("/")
@openapi.tag("Applications")
@openapi.summary("List applications with filters")
@openapi.secured("BearerAuth", "BotApiKey")
@openapi.response(200, {"application/json": ApplicationListResponse})
@require_manager_or_bot()
@validate(query=ApplicationFilterQuery)
async def list_applications(
    request: Request,
    query: ApplicationFilterQuery,
) -> HTTPResponse:
    service = ApplicationService(get_session(request))
    result = await service.list_applications(query)
    return json(result.model_dump(mode="json"), status=200)


@applications_bp.get("/<application_id:int>")
@openapi.tag("Applications")
@openapi.summary("Get application by ID")
@openapi.secured("BearerAuth", "BotApiKey")
@openapi.response(200, {"application/json": ApplicationResponse})
@require_manager_or_bot()
async def get_application(request: Request, application_id: int) -> HTTPResponse:
    service = ApplicationService(get_session(request))
    application = await service.get_application(application_id)
    return json(application.model_dump(mode="json"), status=200)


@applications_bp.post("/")
@openapi.tag("Applications")
@openapi.summary("Create application (manager JWT or MAX bot with X-Max-User-Id)")
@openapi.secured("BearerAuth", "BotApiKey")
@openapi.body({"application/json": ApplicationCreateRequest})
@openapi.response(201, {"application/json": ApplicationResponse})
@require_manager_or_bot(require_bot_manager_header=True)
@validate(json=ApplicationCreateRequest)
async def create_application(
    request: Request,
    body: ApplicationCreateRequest,
) -> HTTPResponse:
    auth = get_auth_context(request)
    actor_id = auth.user.id if auth.user is not None else None
    service = ApplicationService(get_session(request))
    application = await service.create_application(
        body,
        actor_id=actor_id,
        source=auth.source,
    )
    return json(application.model_dump(mode="json"), status=201)


@applications_bp.put("/<application_id:int>")
@openapi.tag("Applications")
@openapi.summary("Full update of application (web managers)")
@openapi.secured("BearerAuth")
@openapi.body({"application/json": ApplicationUpdateRequest})
@openapi.response(200, {"application/json": ApplicationResponse})
@require_manager
@validate(json=ApplicationUpdateRequest)
async def update_application(
    request: Request,
    application_id: int,
    body: ApplicationUpdateRequest,
) -> HTTPResponse:
    auth = get_auth_context(request)
    actor_id = auth.user.id if auth.user is not None else None
    service = ApplicationService(get_session(request))
    application = await service.update_application(
        application_id,
        body,
        actor_id=actor_id,
        source=auth.source,
    )
    return json(application.model_dump(mode="json"), status=200)


@applications_bp.patch("/<application_id:int>/status")
@openapi.tag("Applications")
@openapi.summary("Quickly update application status (manager JWT or MAX bot callback)")
@openapi.secured("BearerAuth", "BotApiKey")
@openapi.body({"application/json": ApplicationStatusPatchRequest})
@openapi.response(200, {"application/json": ApplicationResponse})
@require_manager_or_bot(require_bot_manager_header=True)
@validate(json=ApplicationStatusPatchRequest)
async def patch_application_status(
    request: Request,
    application_id: int,
    body: ApplicationStatusPatchRequest,
) -> HTTPResponse:
    auth = get_auth_context(request)
    actor_id = auth.user.id if auth.user is not None else None
    service = ApplicationService(get_session(request))
    application = await service.update_status(
        application_id,
        status=body.status,
        actor_id=actor_id,
        source=auth.source,
    )
    return json(application.model_dump(mode="json"), status=200)


@applications_bp.delete("/<application_id:int>")
@openapi.tag("Applications")
@openapi.summary("Delete application (web managers)")
@openapi.secured("BearerAuth")
@require_manager
async def delete_application(request: Request, application_id: int) -> HTTPResponse:
    service = ApplicationService(get_session(request))
    await service.delete_application(application_id)
    return empty(status=204)
