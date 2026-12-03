"""All API endpoints: system status, predictions, evaluation and metrics.

Each model keeps its own request/response contract (``app/schemas.py``); a route
only wires validation, the registry lookup, the shared response envelope and the
metrics record. Endpoints are grouped by OpenAPI tag rather than by module,
because the prediction routes are deliberately uniform.
"""

from __future__ import annotations

import datetime as dt
import time
from typing import Any, Callable

from flask import Blueprint, jsonify, request
from pydantic import BaseModel, ValidationError

from app.config import settings
from app.errors import ApiError, BodyParseError, InvalidInputError, UnknownModelError, request_id_of
from app.metrics import metrics_store
from app.model_registry import registry
from app.models.base import ArtifactModel
from app.schemas import (
    SalesEvaluationRequest,
    SalesEvaluationResponse,
    SalesForecastRequest,
    SalesForecastResponse,
)

router = Blueprint("api", __name__)

IN_MEMORY_NOTE = (
    "Metrik teknis disimpan in-memory di proses API dan bersifat sementara: "
    "data hilang ketika proses dihentikan atau di-restart. Tidak ada isi request, header, "
    "atau data pengguna yang disimpan - hanya jumlah request, status code, latency, jumlah inference, dan versi model."
)

# The served artefact is refit on the full history, so a date inside that history
# is in-sample. Out-of-sample figures live in metadata (GET /models/{model_id}).
EVALUATION_NOTE = (
    "Metrik dihitung dari data yang dikirim pada request memakai model yang sedang dilayani. "
    "Artefak yang dilayani dilatih ulang pada seluruh data historis, sehingga tanggal di dalam rentang "
    "historis bersifat in-sample; angka out-of-sample (holdout 28 hari terakhir) tersedia di metadata "
    "artefak melalui GET /api/v1/models/{model_id}."
)

EVALUATION_CONTRACTS: dict[str, type[BaseModel]] = {
    "sales_forecast": SalesEvaluationRequest,
}


def _json_body(model_class: type[BaseModel]) -> BaseModel:
    """Decode and validate the JSON object body against the model contract."""
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise BodyParseError(
            "Input request tidak valid",
            details={"errors": [{"field": "body", "message": "body harus berupa objek JSON", "type": "json_invalid"}]},
        )
    return model_class.model_validate(data)


def _serialize(model_class: type[BaseModel], payload: dict) -> Any:
    """Validate against the response contract, then render JSON exactly like before."""
    try:
        body = model_class.model_validate(payload).model_dump(mode="json")
    except ValidationError as exc:
        # A broken model result is a server-side fault, not a client input error.
        raise ApiError(
            "response tidak sesuai kontrak",
            details={"errors": [{"field": ".".join(str(part) for part in error["loc"]), "type": error["type"]} for error in exc.errors()]},
        ) from exc
    return jsonify(body)


def _run(model_id: str, endpoint: str, request: Any, call: Callable[[ArtifactModel], dict], is_inference: bool) -> dict:
    """Run one model call, record its metrics and add the shared response envelope."""
    started = time.perf_counter()
    model = registry.get(model_id)
    version: str | None = None
    status_code = 500
    try:
        result = call(model)
        version = model.version
        status_code = 200
    except ApiError as exc:
        status_code = exc.status_code
        raise
    finally:
        metrics_store.record_model_call(
            model_id=model_id,
            endpoint=endpoint,
            latency_ms=(time.perf_counter() - started) * 1000,
            status_code=status_code,
            is_inference=is_inference and status_code == 200,
            model_version=version,
        )

    envelope = {
        "request_id": request_id_of(request),
        "model_id": model.model_id,
        "model_version": model.version,
        "task": model.task,
    }
    if endpoint == "evaluate":
        envelope["evaluated_at"] = dt.datetime.now(dt.timezone.utc)
        note = EVALUATION_NOTE
        if isinstance(result.get("metric_note"), str):
            note = f"{note} {result['metric_note']}"
        envelope["note"] = note
    else:
        envelope["generated_at"] = dt.datetime.now(dt.timezone.utc)
    return {**envelope, **result}


def require_evaluate_model(model_id: str) -> str:
    """Reject an unknown model id before the polymorphic evaluation body is validated."""
    if model_id not in EVALUATION_CONTRACTS:
        raise UnknownModelError(f"model '{model_id}' tidak dikenal", details={"known_models": sorted(EVALUATION_CONTRACTS)})
    return model_id


@router.get("/health")
def health() -> Any:
    return jsonify(
        {
            "request_id": request_id_of(request),
            "status": "ok",
            "service": settings.api_title,
            "api_version": settings.api_version,
            "timestamp": dt.datetime.now(dt.timezone.utc),
        }
    )


@router.get("/ready")
def ready() -> Any:
    statuses = registry.statuses()
    ready_models = [item["model_id"] for item in statuses if item["status"] == "ready"]
    body = {
        "request_id": request_id_of(request),
        "status": "ready" if ready_models else "not_ready",
        "ready_models": ready_models,
        "unavailable_models": [item["model_id"] for item in statuses if item["status"] != "ready"],
        "models": statuses,
        "artifacts_root": str(registry.artifacts_root),
    }
    return jsonify(body), 200 if ready_models else 503


@router.get("/models")
def list_models() -> Any:
    models = []
    for status in registry.statuses():
        model = registry.loaded(status["model_id"])
        models.append(
            {
                **status,
                "quality": model.reported_metrics() if model else None,
                "trained_at": model.metadata.get("trained_at") if model else None,
            }
        )
    return jsonify(
        {
            "request_id": request_id_of(request),
            "total_models": len(models),
            "ready_models": len(registry.loaded_ids()),
            "models": models,
        }
    )


@router.get("/models/<model_id>")
def model_info(model_id: str) -> Any:
    return jsonify({"request_id": request_id_of(request), "status": "ready", **registry.get(model_id).info()})


@router.post("/sales-forecast")
def predict_sales_forecast() -> Any:
    payload = _json_body(SalesForecastRequest)
    result = _run("sales_forecast", "predict", request, lambda model: model.predict(payload.model_dump()), is_inference=True)
    return _serialize(SalesForecastResponse, result)


@router.post("/models/<model_id>/evaluate")
def evaluate_model(model_id: str) -> Any:
    require_evaluate_model(model_id)
    payload = _json_body(SalesEvaluationRequest)
    request_class = EVALUATION_CONTRACTS[model_id]
    if not isinstance(payload, request_class):
        raise InvalidInputError(
            f"body request tidak sesuai kontrak evaluasi model '{model_id}'",
            details={"expected": request_class.__name__, "received": type(payload).__name__},
        )
    result = _run(model_id, "evaluate", request, lambda model: model.evaluate(payload.model_dump()), is_inference=False)
    return _serialize(SalesEvaluationResponse, result)


@router.get("/metrics/")
def metrics_summary() -> Any:
    return jsonify(
        {
            "request_id": request_id_of(request),
            "generated_at": dt.datetime.now(dt.timezone.utc),
            "scope": "summary",
            "note": IN_MEMORY_NOTE,
            "summary": metrics_store.summary(),
            "by_model": metrics_store.by_model(),
            "by_endpoint": metrics_store.by_endpoint(),
            "model_versions_in_use": registry.versions(),
        }
    )


@router.get("/metrics/models")
def metrics_by_model() -> Any:
    rows = []
    for status in registry.statuses():
        model = registry.loaded(status["model_id"])
        rows.append(
            {
                "model_id": status["model_id"],
                "status": status["status"],
                "model_version": model.version if model else None,
                "technical": _technical(status["model_id"]),
                "quality": model.reported_metrics() if model else None,
            }
        )
    return jsonify(
        {
            "request_id": request_id_of(request),
            "generated_at": dt.datetime.now(dt.timezone.utc),
            "scope": "per_model",
            "note": IN_MEMORY_NOTE,
            "quality_note": (
                "Metrik kualitas berasal dari data uji (holdout) saat pelatihan, bukan dari trafik API. "
                "Model yang belum tersedia tidak memiliki metrik kualitas."
            ),
            "by_model": rows,
            "by_model_endpoint": metrics_store.by_model_endpoint(),
        }
    )


@router.get("/metrics/models/<model_id>")
def metrics_for_model(model_id: str) -> Any:
    model = registry.get(model_id)
    return jsonify(
        {
            "request_id": request_id_of(request),
            "generated_at": dt.datetime.now(dt.timezone.utc),
            "model_id": model_id,
            "note": IN_MEMORY_NOTE,
            "technical": _technical(model_id),
            "endpoints": [row for row in metrics_store.by_model_endpoint() if row["model_id"] == model_id],
            "model_version": model.version,
        }
    )


@router.post("/metrics/reset")
def reset_metrics() -> Any:
    metrics_store.reset()
    return jsonify({"request_id": request_id_of(request), "status": "reset", "note": IN_MEMORY_NOTE})


def _technical(model_id: str) -> dict[str, Any]:
    for row in metrics_store.by_model():
        if row["model_id"] == model_id:
            return row
    return {
        "model_id": model_id,
        "requests": 0,
        "success": 0,
        "failure": 0,
        "error_rate": 0.0,
        "inferences": 0,
        "latency_ms": {"avg": 0.0, "p50": 0.0, "p95": 0.0},
        "status_codes": {},
        "model_versions": {},
        "latency_samples_kept": 0,
    }
