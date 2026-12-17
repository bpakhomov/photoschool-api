from __future__ import annotations

from pydantic import ValidationError
from sanic import HTTPResponse, Request, Sanic, json
from sanic.exceptions import SanicException


class AppError(Exception):
    status_code: int = 500
    error_code: str = "internal_error"

    def __init__(
        self,
        message: str,
        *,
        status_code: int | None = None,
        error_code: str | None = None,
        details: object = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        if status_code is not None:
            self.status_code = status_code
        if error_code is not None:
            self.error_code = error_code
        self.details = details


class BadRequestError(AppError):
    status_code = 400
    error_code = "bad_request"


class UnauthorizedError(AppError):
    status_code = 401
    error_code = "unauthorized"


class ForbiddenError(AppError):
    status_code = 403
    error_code = "forbidden"


class NotFoundError(AppError):
    status_code = 404
    error_code = "not_found"


class ConflictError(AppError):
    status_code = 409
    error_code = "conflict"


def register_exception_handlers(app: Sanic) -> None:
    @app.exception(AppError)
    async def handle_app_error(_request: Request, exc: AppError) -> HTTPResponse:
        return _error_response(
            status_code=exc.status_code,
            code=exc.error_code,
            message=exc.message,
            details=exc.details,
        )

    @app.exception(ValidationError)
    async def handle_pydantic_error(_request: Request, exc: ValidationError) -> HTTPResponse:
        return _error_response(
            status_code=422,
            code="validation_error",
            message="Request validation failed",
            details=exc.errors(),
        )

    @app.exception(SanicException)
    async def handle_sanic_error(_request: Request, exc: SanicException) -> HTTPResponse:
        status_code = exc.status_code if isinstance(exc.status_code, int) else 500
        return _error_response(
            status_code=status_code,
            code="http_error",
            message=str(exc),
        )


def _error_response(
    *,
    status_code: int,
    code: str,
    message: str,
    details: object = None,
) -> HTTPResponse:
    body: dict[str, object] = {
        "error": {
            "code": code,
            "message": message,
            "details": details,
        }
    }
    return json(body, status=status_code)
