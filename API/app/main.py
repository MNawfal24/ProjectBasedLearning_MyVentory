"""Flask application: middleware, exception handlers and app assembly.

One application serving the model modules. Startup never fails because of a
missing or broken model artefact: ``/api/v1/ready`` reports what loaded.
"""

from __future__ import annotations

import datetime as dt
import logging
import time
import uuid
from typing import Any

from flask import Flask, Response, jsonify, request
from flask.json.provider import DefaultJSONProvider
from flask_cors import CORS
from pydantic import ValidationError
from werkzeug.exceptions import HTTPException

from app import routes
from app.config import settings
from app.errors import ApiError, request_id_of
from app.metrics import metrics_store
from app.model_registry import registry
from app.openapi import register_docs

logging.basicConfig(level=settings.log_level, format="%(asctime)s %(levelname)s %(name)s %(message)s")
logger = logging.getLogger("myventory.api")

REQUEST_ID_HEADER = "X-Request-Id"


class ApiJSONProvider(DefaultJSONProvider):
    """Render dates as ISO 8601 and keep insertion order, like the previous stack."""

    sort_keys = False

    @staticmethod
    def default(value: Any) -> Any:
        if isinstance(value, (dt.datetime, dt.date)):
            return value.isoformat()
        return DefaultJSONProvider.default(value)


def create_app() -> Flask:
    app = Flask(__name__)
    app.json = ApiJSONProvider(app)

    CORS(
        app,
        resources={r"/*": {"origins": "*"}},
        methods=["GET", "POST", "OPTIONS"],
        allow_headers="*",
        expose_headers=[REQUEST_ID_HEADER],
        supports_credentials=False,
    )

    registry.load_all()
    logger.info("API siap: %d/%d model dimuat", len(registry.loaded_ids()), len(registry.statuses()))

    @app.before_request
    def request_context() -> None:
        from flask import g

        g.request_id = request.headers.get(REQUEST_ID_HEADER) or uuid.uuid4().hex
        g.started = time.perf_counter()

    @app.after_request
    def finish_request(response: Response) -> Response:
        from flask import g

        request_id = getattr(g, "request_id", None)
        if request_id:
            response.headers[REQUEST_ID_HEADER] = request_id
        started = getattr(g, "started", None)
        if started is not None:
            metrics_store.record_request(
                endpoint=_endpoint_label(),
                latency_ms=(time.perf_counter() - started) * 1000,
                status_code=response.status_code,
            )
        return response

    register_exception_handlers(app)
    app.register_blueprint(routes.router, url_prefix=settings.api_prefix)
    register_docs(app)

    @app.get("/")
    def root() -> Any:
        return jsonify(
            {
                "service": settings.api_title,
                "api_version": settings.api_version,
                "docs": "/docs",
                "api_prefix": settings.api_prefix,
                "ready": f"{settings.api_prefix}/ready",
            }
        )

    return app


def _endpoint_label() -> str:
    """Route template for the metric label, falling back to the raw path."""
    rule = request.url_rule
    return rule.rule if rule is not None else request.path


def register_exception_handlers(app: Flask) -> None:
    @app.errorhandler(ApiError)
    def api_error_handler(exc: ApiError) -> Any:
        return jsonify(_error_body(exc.code, exc.message, exc.details)), exc.status_code

    @app.errorhandler(ValidationError)
    def validation_handler(exc: ValidationError) -> Any:
        details = {
            "errors": [
                {
                    "field": ".".join(str(part) for part in error["loc"]) or "body",
                    "message": error["msg"],
                    "type": error["type"],
                }
                for error in exc.errors()
            ]
        }
        return jsonify(_error_body("validation_error", "Input request tidak valid", details)), 422

    @app.errorhandler(HTTPException)
    def http_error_handler(exc: HTTPException) -> Any:
        return jsonify(_error_body("http_error", str(exc.description), {})), exc.code or 500

    @app.errorhandler(Exception)
    def unhandled_handler(exc: Exception) -> Any:
        logger.exception("unhandled error pada %s", request.path)
        return jsonify(_error_body("internal_error", "Terjadi kesalahan internal", {})), 500


def _error_body(code: str, message: str, details: dict) -> dict:
    return {
        "request_id": request_id_of(request),
        "error": {"code": code, "message": message, "details": details},
    }


app = create_app()
