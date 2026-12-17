from __future__ import annotations

from sanic import Blueprint, HTTPResponse, Request, json
from sanic_ext import openapi, validate

from app.api.dependencies import get_session, require_master_manager
from app.schemas.broadcast import MaxBroadcastRequest, MaxBroadcastStubResponse
from app.services.broadcast_service import BroadcastService

broadcasts_bp = Blueprint("broadcasts", url_prefix="/broadcasts")


@broadcasts_bp.post("/max")
@openapi.tag("Broadcasts")
@openapi.summary("Stub endpoint for MAX broadcast by user max_chat_id (master_manager only)")
@openapi.secured("BearerAuth")
@openapi.body({"application/json": MaxBroadcastRequest})
@openapi.response(202, {"application/json": MaxBroadcastStubResponse})
@require_master_manager
@validate(json=MaxBroadcastRequest)
async def trigger_max_broadcast(
    request: Request,
    body: MaxBroadcastRequest,
) -> HTTPResponse:
    service = BroadcastService(get_session(request))
    result = await service.plan_max_broadcast(body)
    return json(result.model_dump(mode="json"), status=202)
