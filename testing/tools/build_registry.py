"""Bangun docs/tc_registry.json dari workbook Test Scenario/Case asli.

Pemakaian:  python tools/build_registry.py <path-ke-workbook.xlsx>
Registry dipakai pelaporan agar setiap Test Case ID tetap sama dengan dokumen sumber.
Sheet 'Test Case' dibaca apa adanya; tidak ada isi yang diubah.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import openpyxl

OUT = Path(__file__).resolve().parents[1] / "docs" / "tc_registry.json"


def build(workbook: Path) -> dict:
    wb = openpyxl.load_workbook(workbook, data_only=True)
    ws = wb["Test Case"]
    header = [c.value for c in ws[1]]
    idx = {name: header.index(name) for name in header if name}
    cases = {}
    for row in ws.iter_rows(min_row=2, values_only=True):
        if not row[0]:
            continue
        cases[row[0]] = {
            "id": row[0],
            "scenario": row[idx["Scenario ID"]],
            "platform": row[idx["Platform"]],
            "module": row[idx["Module"]],
            "title": row[idx["Test Case Title"]],
            "objective": row[idx["Objective"]],
            "preconditions": row[idx["Precondition"]],
            "test_data": row[idx["Test Data"]],
            "steps": row[idx["Test Steps"]],
            "expected": row[idx["Expected Result"]],
            "priority": row[idx["Priority"]],
            "source": row[idx["Source / Evidence Basis"]],
            "notes": row[idx["Notes / Clarification"]],
        }
    scenarios = {}
    for row in wb["Test Scenario"].iter_rows(min_row=2, values_only=True):
        if row[0]:
            scenarios[row[0]] = {"id": row[0], "platform": row[1], "title": row[2], "objective": row[3], "priority": row[4]}
    return {"schema": "myventory-registry/1", "scenarios": scenarios, "cases": cases}


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    data = build(Path(sys.argv[1]))
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"{len(data['scenarios'])} scenario, {len(data['cases'])} test case -> {OUT}")
