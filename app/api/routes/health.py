from __future__ import annotations

from sanic import Blueprint, HTTPResponse, Request, json
from sanic_ext import openapi
from sqlalchemy import text

from app.api.dependencies import get_session

health_bp = Blueprint("health", url_prefix="/health")


@health_bp.get("/")
@openapi.tag("System")
@openapi.summary("Health check with PostgreSQL connectivity probe")
async def health_check(request: Request) -> HTTPResponse:
    session = get_session(request)
    await session.execute(text("SELECT 1"))
    return json({"status": "ok", "database": "ok"}, status=200)
