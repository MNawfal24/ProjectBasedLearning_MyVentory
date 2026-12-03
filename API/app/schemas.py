"""Request and response contracts for all endpoints.

Each model gets its own request/response classes because result shapes differ.
The shared envelope (``request_id``, ``model_id``, ``model_version``, ``task``,
``generated_at``) is added by the routes, so those fields are repeated per
response model rather than inherited from a base class.
"""

from __future__ import annotations

import datetime as dt

from pydantic import BaseModel, ConfigDict, Field

# Sales forecasting
SALES_FORECAST_EXAMPLE = {"outlet": "SHOP001", "horizon_days": 7}


class SalesForecastRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", json_schema_extra={"example": SALES_FORECAST_EXAMPLE})

    outlet: str | None = Field(..., description="Kode outlet. Null berarti agregat seluruh outlet pada artefak.")
    horizon_days: int = Field(7, ge=1, le=14, description="Jumlah hari yang diprediksi, mulai hari setelah data historis terakhir.")


class SalesForecastPoint(BaseModel):
    date: dt.date
    predicted_net_sales: float = Field(..., description="Prediksi total NetSales pada hari tersebut (IDR).")


class SalesHistoryPoint(BaseModel):
    date: dt.date
    net_sales: float


class SalesForecastSummary(BaseModel):
    total_predicted_net_sales: float
    average_daily_net_sales: float
    last_7_days_actual_net_sales: float
    change_vs_last_7_days_pct: float | None = Field(
        None,
        description="Perubahan total prediksi terhadap total 7 hari aktual terakhir (persen).",
    )


class SalesForecastResponse(BaseModel):
    request_id: str
    model_id: str
    model_version: str
    task: str
    generated_at: dt.datetime
    outlet: str | None
    currency: str = "IDR"
    horizon_days: int
    history_end: dt.date = Field(..., description="Tanggal terakhir yang tersedia di data historis model.")
    predictions: list[SalesForecastPoint]
    summary: SalesForecastSummary
    recent_history: list[SalesHistoryPoint] = Field(..., description="7 hari aktual terakhir dari data historis model.")


class SalesActualPoint(BaseModel):
    date: dt.date
    outlet: str
    net_sales: float = Field(..., ge=0)


class SalesEvaluationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    actuals: list[SalesActualPoint] = Field(..., min_length=1, max_length=5000, description="Data aktual berlabel untuk dihitung metriknya.")


class SalesEvaluationResponse(BaseModel):
    note: str = Field(..., description="Catatan cara metrik dihitung dan keterbatasannya.")
    request_id: str
    model_id: str
    model_version: str
    evaluated_at: dt.datetime
    rows_evaluated: int
    rows_skipped: int = Field(..., description="Baris yang dilewati karena tanggalnya di luar rentang fitur model.")
    skipped_reason: str | None = None
    metrics: dict[str, float]
    baseline_metrics: dict[str, float] = Field(
        ...,
        description="Metrik pembanding naif: nilai aktual 7 hari sebelumnya (sama hari, minggu lalu).",
    )
    sample: list[dict]
