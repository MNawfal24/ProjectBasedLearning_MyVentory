"""OpenAPI document and the Swagger/ReDoc pages served by the Flask app.

The spec is generated from the same Pydantic contracts used to validate
requests, so the documented payloads stay in sync with ``app/schemas.py``.
"""

from __future__ import annotations

from typing import Any

from flask import Flask, Response, jsonify
from pydantic import BaseModel

from app.config import settings
from app.schemas import (
    SalesEvaluationRequest,
    SalesEvaluationResponse,
    SalesForecastRequest,
    SalesForecastResponse,
)

MODEL_ID_PARAMETER = {
    "name": "model_id",
    "in": "path",
    "required": True,
    "schema": {"type": "string"},
}


def _components(models: list[type[BaseModel]]) -> dict[str, Any]:
    schemas: dict[str, Any] = {}
    for model in models:
        schema = model.model_json_schema(ref_template="#/components/schemas/{model}")
        for name, definition in schema.pop("$defs", {}).items():
            schemas.setdefault(name, definition)
        schemas[model.__name__] = schema
    return schemas


def _ref(model: type[BaseModel]) -> dict[str, str]:
    return {"$ref": f"#/components/schemas/{model.__name__}"}


def _body(model: type[BaseModel]) -> dict[str, Any]:
    return {"required": True, "content": {"application/json": {"schema": _ref(model)}}}


def _ok(schema: dict[str, Any] | None = None, description: str = "Successful Response") -> dict[str, Any]:
    content = {"application/json": {"schema": schema or {"type": "object"}}}
    return {"description": description, "content": content}


OPERATIONS: list[dict[str, Any]] = [
    {
        "path": "/health",
        "method": "get",
        "tag": "system",
        "summary": "Health check API",
        "description": (
            "Memeriksa bahwa proses API hidup. Endpoint ini tidak bergantung pada artefak model, "
            "sehingga tetap 200 walaupun semua model belum tersedia."
        ),
        "responses": {"200": _ok()},
    },
    {
        "path": "/ready",
        "method": "get",
        "tag": "system",
        "summary": "Readiness check model",
        "description": (
            "Melaporkan model mana yang sudah dimuat dan siap menerima request. "
            "Status HTTP 200 bila minimal satu model siap, 503 bila tidak ada model yang siap."
        ),
        "responses": {
            "200": _ok(description="Minimal satu model siap"),
            "503": _ok(description="Tidak ada model yang siap"),
        },
    },
    {
        "path": "/models",
        "method": "get",
        "tag": "system",
        "summary": "Daftar model dan statusnya",
        "description": "Menampilkan model yang dikontrakkan API beserta status kesiapan, versi, dan metrik kualitas hasil pelatihan.",
        "responses": {"200": _ok()},
    },
    {
        "path": "/models/{model_id}",
        "method": "get",
        "tag": "system",
        "summary": "Informasi dan versi satu model",
        "description": "Menampilkan identitas, versi, daftar fitur, catatan pelatihan, metrik kualitas, dan daftar berkas artefak satu model.",
        "parameters": [MODEL_ID_PARAMETER],
        "responses": {"200": _ok()},
    },
    {
        "path": "/sales-forecast",
        "method": "post",
        "tag": "predictions",
        "summary": "Sales forecasting",
        "description": (
            "Memprediksi total penjualan harian (NetSales) satu outlet, atau agregat semua outlet bila "
            "``outlet`` null. Satu model Gradient Boosting global memakai fitur kalender, lag/rolling, dan "
            "kode outlet; prediksi bersifat rekursif, hasil hari sebelumnya dipakai sebagai input hari berikutnya."
        ),
        "request": SalesForecastRequest,
        "response_model": SalesForecastResponse,
        "responses": {"200": _ok(_ref(SalesForecastResponse)), "422": _ok(description="Input request tidak valid")},
    },
    {
        "path": "/models/{model_id}/evaluate",
        "method": "post",
        "tag": "predictions",
        "summary": "Evaluasi model dengan data aktual berlabel",
        "description": (
            "Menghitung metrik kualitas model dari data aktual berlabel yang dikirim pada request. "
            "Bentuk body mengikuti model yang dipilih: sales_forecast memakai pasangan tanggal/outlet + NetSales aktual. "
            "Metrik hanya dihitung bila datanya valid - tidak ada nilai evaluasi fiktif."
        ),
        "parameters": [MODEL_ID_PARAMETER],
        "request": SalesEvaluationRequest,
        "response_model": SalesEvaluationResponse,
        "responses": {"200": _ok(_ref(SalesEvaluationResponse)), "422": _ok(description="Input request tidak valid")},
    },
    {
        "path": "/metrics/",
        "method": "get",
        "tag": "metrics",
        "summary": "Ringkasan metrik teknis API",
        "description": "Jumlah request, request sukses/gagal, error rate, latency rata-rata/p50/p95, dan jumlah inference per model.",
        "responses": {"200": _ok()},
    },
    {
        "path": "/metrics/models",
        "method": "get",
        "tag": "metrics",
        "summary": "Metrik teknis per model",
        "description": "Metrik teknis dipisah per model (dan per endpoint), dilengkapi metrik kualitas hasil pelatihan bila tersedia.",
        "responses": {"200": _ok()},
    },
    {
        "path": "/metrics/models/{model_id}",
        "method": "get",
        "tag": "metrics",
        "summary": "Metrik teknis satu model",
        "description": "Metrik teknis satu model, termasuk rincian per endpoint, jumlah inference, dan versi model yang dipakai.",
        "parameters": [MODEL_ID_PARAMETER],
        "responses": {"200": _ok()},
    },
    {
        "path": "/metrics/reset",
        "method": "post",
        "tag": "metrics",
        "summary": "Reset metrik teknis",
        "description": "Mengosongkan penghitung metrik in-memory. Berguna untuk pengujian dan pengukuran ulang.",
        "responses": {"200": _ok()},
    },
]

MODELS = [SalesForecastRequest, SalesForecastResponse, SalesEvaluationRequest, SalesEvaluationResponse]


def build_spec() -> dict[str, Any]:
    paths: dict[str, Any] = {}
    for operation in OPERATIONS:
        entry: dict[str, Any] = {
            "tags": [operation["tag"]],
            "summary": operation["summary"],
            "description": operation["description"],
            "responses": operation["responses"],
        }
        if "parameters" in operation:
            entry["parameters"] = operation["parameters"]
        if "request" in operation:
            entry["requestBody"] = _body(operation["request"])
        paths.setdefault(settings.api_prefix + operation["path"], {})[operation["method"]] = entry

    return {
        "openapi": "3.1.0",
        "info": {
            "title": settings.api_title,
            "version": settings.api_version,
            "description": (
                "REST API Smart Inventory yang menyediakan layanan prediksi machine learning: "
                "sales forecasting.\n\n"
                "Setiap model dimuat dari artefaknya sendiri di ``API/artifacts/<model_id>/<versi>`` dan "
                "dapat gagal dimuat tanpa menghentikan aplikasi - periksa ``GET /api/v1/ready``."
            ),
        },
        "paths": paths,
        "components": {"schemas": _components(MODELS)},
    }


SWAGGER_HTML = """<!DOCTYPE html>
<html lang="id">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{title} - Swagger UI</title>
  <link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/swagger-ui-dist@5/swagger-ui.css">
</head>
<body>
  <div id="swagger-ui"></div>
  <script src="https://cdn.jsdelivr.net/npm/swagger-ui-dist@5/swagger-ui-bundle.js"></script>
  <script>SwaggerUIBundle({{url: "/openapi.json", dom_id: "#swagger-ui", deepLinking: true}});</script>
</body>
</html>
"""

REDOC_HTML = """<!DOCTYPE html>
<html lang="id">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{title} - ReDoc</title>
</head>
<body>
  <redoc spec-url="/openapi.json"></redoc>
  <script src="https://cdn.jsdelivr.net/npm/redoc@next/bundles/redoc.standalone.js"></script>
</body>
</html>
"""


def register_docs(app: Flask) -> None:
    @app.get("/openapi.json")
    def openapi_spec() -> Any:
        return jsonify(build_spec())

    @app.get("/docs")
    def swagger_ui() -> Response:
        return Response(SWAGGER_HTML.format(title=settings.api_title), mimetype="text/html")

    @app.get("/redoc")
    def redoc_ui() -> Response:
        return Response(REDOC_HTML.format(title=settings.api_title), mimetype="text/html")
