"""Typed error responses: {code, message, details?}. Never exposes stack traces."""

import logging

import psycopg
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.auth.errors import AuthError
from app.db.errors import DatabaseUnavailable

log = logging.getLogger("app.errors")

_CODES = {404: "not_found", 405: "method_not_allowed"}


def _body(code: str, message: str, details: object | None = None) -> dict:
    body: dict = {"code": code, "message": message}
    if details is not None:
        body["details"] = details
    return body


class ApiError(Exception):
    """A typed, expected failure with a safe public message."""

    def __init__(
        self,
        code: str,
        message: str,
        status: int,
        details: object | None = None,
        headers: dict[str, str] | None = None,
    ):
        self.code, self.message, self.status, self.details = code, message, status, details
        self.headers = headers
        super().__init__(code)


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(ApiError)
    async def api_error(_: Request, exc: ApiError) -> JSONResponse:
        return JSONResponse(
            _body(exc.code, exc.message, exc.details), status_code=exc.status, headers=exc.headers
        )

    @app.exception_handler(StarletteHTTPException)
    async def http_error(_: Request, exc: StarletteHTTPException) -> JSONResponse:
        code = _CODES.get(exc.status_code, "http_error")
        return JSONResponse(
            _body(code, str(exc.detail)), status_code=exc.status_code, headers=exc.headers
        )

    @app.exception_handler(AuthError)
    async def auth_error(_: Request, exc: AuthError) -> JSONResponse:
        headers = {"WWW-Authenticate": "Bearer"} if exc.status == 401 else None
        return JSONResponse(
            _body(exc.code, exc.public_message), status_code=exc.status, headers=headers
        )

    @app.exception_handler(DatabaseUnavailable)
    async def database_unavailable(_: Request, exc: DatabaseUnavailable) -> JSONResponse:
        return JSONResponse(_body(exc.code, exc.public_message), status_code=exc.status)

    @app.exception_handler(psycopg.Error)
    async def database_error(_: Request, exc: psycopg.Error) -> JSONResponse:
        # Unexpected database error. Log the class only: messages can contain data or identifiers.
        log.error("unexpected database error (%s)", type(exc).__name__)
        return JSONResponse(_body("internal_error", "Internal server error"), status_code=500)

    @app.exception_handler(RequestValidationError)
    async def validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
        # Report locations and messages only; never echo submitted input values.
        details = [{"path": list(e["loc"]), "message": e["msg"]} for e in exc.errors()]
        return JSONResponse(_body("invalid_request", "Invalid request", details), status_code=422)
