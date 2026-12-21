"""Structured JSON error responses and exception handlers for the API."""

from typing import Any

from flask import Flask, jsonify
from werkzeug.exceptions import HTTPException


class APIError(Exception):
    """Domain-level error carrying an HTTP status code and machine-readable code."""

    def __init__(
        self,
        message: str,
        status_code: int = 400,
        code: str = "BAD_REQUEST",
        details: Any = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.code = code
        self.details = details


def error_response(
    message: str,
    status_code: int,
    code: str,
    details: Any = None,
):
    """Build a uniform JSON error payload."""
    payload: dict[str, Any] = {
        "success": False,
        "error": {
            "code": code,
            "message": message,
        },
    }
    if details is not None:
        payload["error"]["details"] = details
    return jsonify(payload), status_code


def register_error_handlers(app: Flask) -> None:
    """Attach global error handlers so API routes always return JSON."""

    @app.errorhandler(APIError)
    def handle_api_error(err: APIError):
        from app.extensions import db

        db.session.rollback()
        return error_response(err.message, err.status_code, err.code, err.details)

    @app.errorhandler(HTTPException)
    def handle_http_exception(err: HTTPException):
        code = (err.name or "HTTP_ERROR").upper().replace(" ", "_")
        return error_response(
            err.description or "An HTTP error occurred.",
            err.code or 500,
            code,
        )

    @app.errorhandler(Exception)
    def handle_unexpected_error(err: Exception):
        app.logger.exception("Unhandled server exception: %s", err)
        message = str(err) if app.debug else "An unexpected internal error occurred."
        return error_response(message, 500, "INTERNAL_SERVER_ERROR")
