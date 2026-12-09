"""Unit Testing (data): persamaan ledger pada ML/data/Stock.csv.

TC-WEB-STOCK-003 mengacu pada OpeningStock + StockIn - StockOut = ClosingStock. Kolom itu hanya ada
pada dataset (bukan di database), lihat klarifikasi CR-05. Tes ini tidak butuh Flask/jaringan.
"""
from __future__ import annotations

import os
from pathlib import Path

import pytest

from common.safety import blocked
from common.settings import TESTING_ROOT

pytestmark = pytest.mark.clarification("CR-05")


@pytest.fixture(scope="module")
def stock_df():
    import pandas as pd

    path = Path(os.getenv("STOCK_CSV") or TESTING_ROOT.parent / "ML" / "data" / "Stock.csv")
    if not path.exists():
        blocked(f"Dataset {path} tidak ditemukan.")
    return pd.read_csv(path)


@pytest.mark.tc("TC-WEB-STOCK-003")
def test_closing_stock_equals_opening_plus_in_minus_out(stock_df):
    """Setiap baris: Opening + In - Out = Closing; tidak ada saldo penutup negatif."""
    broken = stock_df[stock_df.OpeningStock + stock_df.StockIn - stock_df.StockOut != stock_df.ClosingStock]
    assert broken.empty, f"{len(broken)} baris melanggar persamaan ledger, contoh: {broken.head(3).to_dict('records')}"
    assert (stock_df.ClosingStock >= 0).all()


@pytest.mark.tc("TC-WEB-STOCK-003", status=False)
def test_opening_stock_continues_previous_closing(stock_df):
    """Saldo awal hari berikutnya sama dengan saldo akhir hari sebelumnya per outlet-produk; tidak ada kunci ganda."""
    ordered = stock_df.sort_values(["Outlet", "ItemID", "Date"]).copy()
    assert not ordered.duplicated(["Date", "Outlet", "ItemID"]).any()
    ordered["previous_closing"] = ordered.groupby(["Outlet", "ItemID"]).ClosingStock.shift()
    follow = ordered.dropna(subset=["previous_closing"])
    assert (follow.OpeningStock == follow.previous_closing).all()


@pytest.mark.supp("AUTO-UNIT-DATA-001")
def test_stock_dataset_columns_and_minimums(stock_df):
    """Kolom wajib ada dan MinimumStock tidak negatif."""
    assert {"Date", "Outlet", "ItemID", "OpeningStock", "StockIn", "StockOut", "ClosingStock", "MinimumStock"} <= set(stock_df.columns)
    assert (stock_df.MinimumStock >= 0).all()
