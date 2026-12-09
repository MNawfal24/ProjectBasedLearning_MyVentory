"""Fungsi bantu untuk tes API backend (diimpor langsung, bukan fixture)."""
from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal


def money(value) -> float:
    return float(Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def stock_of(backend, token, product_id, outlet_id):
    data = backend.get(f"/products/{product_id}", token=token, params={"outlet_id": outlet_id}).json()["data"]
    return data["stock"], data["min_stock"]
