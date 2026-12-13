"""Akses ke registry Test Case (diturunkan dari workbook Excel asli)."""
from __future__ import annotations

import json
from functools import lru_cache

from .settings import TESTING_ROOT

REGISTRY_PATH = TESTING_ROOT / "docs" / "tc_registry.json"


@lru_cache(maxsize=1)
def load() -> dict:
    if not REGISTRY_PATH.exists():
        return {"scenarios": {}, "cases": {}}
    return json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))


def case(tc_id: str) -> dict:
    return load()["cases"].get(tc_id, {})


def all_case_ids() -> list[str]:
    return list(load()["cases"].keys())


def scenario_of(tc_id: str) -> str:
    return case(tc_id).get("scenario", "")
