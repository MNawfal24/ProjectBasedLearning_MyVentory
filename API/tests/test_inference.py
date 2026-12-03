"""Inference tests against the real artefacts in API/artifacts.

These are not mock tests: every case here exercises the estimator loaded from
``API/artifacts``. Cases for unavailable models live in
``test_availability.py``.
"""

from __future__ import annotations

import datetime as dt

import pytest


def require_ready(client, model_id: str) -> None:
    if model_id not in client.get("/api/v1/ready").get_json()["ready_models"]:
        pytest.skip(f"model {model_id} tidak tersedia pada artefak")


def test_sales_forecast_is_deterministic_and_ordered(client):
    require_ready(client, "sales_forecast")
    payload = {"outlet": "SHOP001", "horizon_days": 5}
    first = client.post("/api/v1/sales-forecast", json=payload).get_json()
    second = client.post("/api/v1/sales-forecast", json=payload).get_json()

    assert [point["predicted_net_sales"] for point in first["predictions"]] == [
        point["predicted_net_sales"] for point in second["predictions"]
    ]
    dates = [dt.date.fromisoformat(point["date"]) for point in first["predictions"]]
    assert dates[0] == dt.date.fromisoformat(first["history_end"]) + dt.timedelta(days=1)
    assert dates == sorted(dates)
    assert len(dates) == 5
    assert all(point["predicted_net_sales"] > 0 for point in first["predictions"])
    assert len(first["recent_history"]) == 7
    assert first["summary"]["total_predicted_net_sales"] == pytest.approx(
        sum(point["predicted_net_sales"] for point in first["predictions"]), rel=1e-6
    )


def test_sales_forecast_supports_all_outlets_aggregate(client):
    require_ready(client, "sales_forecast")
    aggregate = client.post("/api/v1/sales-forecast", json={"outlet": None, "horizon_days": 3})
    assert aggregate.status_code == 200, aggregate.text
    body = aggregate.get_json()
    assert body["outlet"] is None
    per_outlet = sum(
        client.post("/api/v1/sales-forecast", json={"outlet": outlet, "horizon_days": 3}).get_json()["summary"]["total_predicted_net_sales"]
        for outlet in ("SHOP001", "SHOP002", "SHOP003")
    )
    assert body["summary"]["total_predicted_net_sales"] == pytest.approx(per_outlet, rel=1e-6)


def test_sales_forecast_magnitude_is_plausible_against_recent_actuals(client):
    require_ready(client, "sales_forecast")
    body = client.post("/api/v1/sales-forecast", json={"outlet": "SHOP001", "horizon_days": 7}).get_json()
    recent_avg = body["summary"]["last_7_days_actual_net_sales"] / 7
    predicted_avg = body["summary"]["average_daily_net_sales"]
    # the holdout WAPE of this model is ~0.05; a 4x band catches a broken feature path
    assert 0.25 * recent_avg < predicted_avg < 4 * recent_avg
