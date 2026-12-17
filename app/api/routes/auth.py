from __future__ import annotations

from sanic import Blueprint, HTTPResponse, Request, json
from sanic_ext import openapi, validate

from app.api.dependencies import get_auth_context, get_session, get_settings, require_manager
from app.schemas.auth import (
    AuthUserResponse,
    LoginRequest,
    LogoutRequest,
    RefreshRequest,
    TokenPairResponse,
)
from app.services.auth_service import AuthService

auth_bp = Blueprint("auth", url_prefix="/auth")


@auth_bp.post("/login")
@openapi.tag("Auth")
@openapi.summary("Manager login with login and password")
@openapi.body({"application/json": LoginRequest})
@openapi.response(200, {"application/json": TokenPairResponse})
@validate(json=LoginRequest)
async def login(request: Request, body: LoginRequest) -> HTTPResponse:
    service = AuthService(get_session(request), get_settings(request))
    tokens = await service.login(login=body.login, password=body.password)
    return json(tokens.model_dump(mode="json"), status=200)


@auth_bp.post("/refresh")
@openapi.tag("Auth")
@openapi.summary("Rotate refresh token and issue new JWT pair")
@openapi.body({"application/json": RefreshRequest})
@openapi.response(200, {"application/json": TokenPairResponse})
@validate(json=RefreshRequest)
async def refresh(request: Request, body: RefreshRequest) -> HTTPResponse:
    service = AuthService(get_session(request), get_settings(request))
    tokens = await service.refresh(raw_refresh_token=body.refresh_token)
    return json(tokens.model_dump(mode="json"), status=200)


@auth_bp.post("/logout")
@openapi.tag("Auth")
@openapi.summary("Revoke refresh token")
@openapi.secured("BearerAuth")
@openapi.body({"application/json": LogoutRequest})
@require_manager
@validate(json=LogoutRequest)
async def logout(request: Request, body: LogoutRequest) -> HTTPResponse:
    service = AuthService(get_session(request), get_settings(request))
    await service.logout(raw_refresh_token=body.refresh_token)
    return json({"status": "logged_out"}, status=200)


@auth_bp.get("/me")
@openapi.tag("Auth")
@openapi.summary("Get current authenticated manager profile")
@openapi.secured("BearerAuth")
@openapi.response(200, {"application/json": AuthUserResponse})
@require_manager
async def me(request: Request) -> HTTPResponse:
    auth = get_auth_context(request)
    assert auth.user is not None
    profile = AuthService.to_auth_user(auth.user)
    return json(profile.model_dump(mode="json"), status=200)
