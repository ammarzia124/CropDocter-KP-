"""Every error leaves the API as {"error": {"code": "...", "message": "..."}}."""
import logging

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

log = logging.getLogger(__name__)


class ApiError(HTTPException):
    def __init__(self, status, code, message, headers=None):
        super().__init__(status_code=status, detail=message, headers=headers)
        self.code = code


def not_found():
    # Also used for another user's item, so nobody can find out which ids exist.
    return ApiError(404, "not_found", "Not found")


def invalid(message):
    return ApiError(422, "invalid_request", message)


def _answer(status, code, message, headers=None):
    return JSONResponse({"error": {"code": code, "message": message}}, status, headers)


def add_error_handlers(app: FastAPI):
    @app.exception_handler(HTTPException)
    async def http_error(request, exc):
        if isinstance(exc, ApiError):
            return _answer(exc.status_code, exc.code, exc.detail, exc.headers)
        if exc.status_code == 404:
            return _answer(404, "not_found", "Not found")
        # 400 (broken body) becomes 422, as the API contract says.
        status = 422 if exc.status_code == 400 else exc.status_code
        return _answer(status, "invalid_request", str(exc.detail), exc.headers)

    @app.exception_handler(RequestValidationError)
    async def validation_error(request, exc):
        # Name the fields only. Never repeat the values: they can be private.
        fields = sorted({".".join(str(p) for p in e["loc"]) for e in exc.errors()})
        return _answer(422, "invalid_request", "Please check: " + ", ".join(fields))

    @app.exception_handler(Exception)
    async def unexpected_error(request, exc):
        return _answer(500, "service", "Something went wrong. Please try again.")
