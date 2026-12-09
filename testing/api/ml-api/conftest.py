from __future__ import annotations

import datetime as dt
import os
from pathlib import Path

import pytest

from common.client import Api
from common.safety import blocked
from common.settings import TESTING_ROOT, settings


@pytest.fixture(autouse=True)
def _need_ml(ml_up):
    """Semua tes di folder ini butuh ML API aktif; bila tidak, BLOCKED."""


@pytest.fixture(scope="session")
def ml_root():
    """Alamat dasar ML API tanpa prefix /api/v1 (untuk /openapi.json)."""
    return Api(settings.ml_api_url.removesuffix("/api/v1"))


@pytest.fixture(scope="session")
def ml_empty():
    """Instans ML API tanpa artefak (profil Compose 'noartifact'); BLOCKED bila tidak dikonfigurasi."""
    url = os.getenv("ML_API_EMPTY_URL", "")
    if not url:
        blocked("ML_API_EMPTY_URL belum diisi (jalankan profil 'noartifact' pada stack QA).")
    api = Api(url)
    try:
        api.get("/health", timeout=8)
    except Exception as exc:  # noqa: BLE001
        blocked(f"Instans ML tanpa artefak tidak dapat dijangkau di {url} ({type(exc).__name__}).")
    return api


@pytest.fixture(scope="session")
def daily_actuals():
    """Penjualan harian per outlet dari ML/data/Transactions.csv (data aktual untuk evaluasi)."""
    import pandas as pd

    path = Path(os.getenv("TRANSACTIONS_CSV") or TESTING_ROOT.parent / "ML" / "data" / "Transactions.csv")
    if not path.exists():
        blocked(f"Dataset {path} tidak ditemukan.")
    df = pd.read_csv(path)
    df["date"] = pd.to_datetime(df["Date"]).dt.date
    daily = df.groupby(["Outlet", "date"])["NetSales"].sum().reset_index()
    last_day = daily["date"].max()
    window = [last_day - dt.timedelta(days=n) for n in range(6, -1, -1)]
    return [
        {"date": row.date.isoformat(), "outlet": row.Outlet, "net_sales": round(float(row.NetSales), 2)}
        for row in daily[daily["date"].isin(window)].itertuples()
    ]
