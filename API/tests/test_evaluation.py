"""Evaluation endpoint tests driven by the real dataset."""

from __future__ import annotations

import datetime as dt
import pathlib

import pandas as pd
import pytest

REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]
DATA_PATH = REPO_ROOT / "ML" / "data" / "Transactions.csv"


@pytest.fixture(scope="module")
def transactions() -> pd.DataFrame:
    if not DATA_PATH.exists():
        pytest.skip("dataset Transactions.csv tidak tersedia")
    df = pd.read_csv(DATA_PATH)
    df["date"] = pd.to_datetime(df["Date"]).dt.date
    return df


def require_ready(client, model_id: str) -> None:
    if model_id not in client.get("/api/v1/ready").get_json()["ready_models"]:
        pytest.skip(f"model {model_id} tidak tersedia pada artefak")


def test_sales_forecast_evaluation_on_real_actuals(client, transactions):
    require_ready(client, "sales_forecast")
    daily = transactions.groupby(["Outlet", "date"])["NetSales"].sum().reset_index()
    last_day = daily["date"].max()
    window = [last_day - dt.timedelta(days=offset) for offset in range(6, -1, -1)]
    actuals = [
        {"date": row.date.isoformat(), "outlet": row.Outlet, "net_sales": round(float(row.NetSales), 2)}
        for row in daily[daily["date"].isin(window)].itertuples()
    ]
    response = client.post("/api/v1/models/sales_forecast/evaluate", json={"actuals": actuals})
    assert response.status_code == 200, response.text
    body = response.get_json()
    assert body["model_id"] == "sales_forecast"
    assert body["rows_evaluated"] == len(actuals)
    assert body["rows_skipped"] == 0
    for key in ("mae", "rmse", "wape"):
        assert body["metrics"][key] >= 0
        assert body["baseline_metrics"][key] >= 0
    assert body["metrics"]["wape"] < 1.0, "model harus mengalahkan prediksi nol pada data uji"
    assert len(body["sample"]) == min(10, len(actuals))
    assert "in-sample" in body["note"]
