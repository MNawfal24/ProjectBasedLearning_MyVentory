"""Plugin pytest: mencatat hasil tiap tes ke reports/raw/pytest-*.json.

Aturan status (tidak pernah mengisi PASS sebelum tes benar-benar jalan):
  lulus                      -> PASS
  gagal assertion/error      -> FAIL
  dilewati dengan 'BLOCKED:' -> BLOCKED  (lingkungan/layanan tidak tersedia)
  dilewati lainnya           -> SKIPPED
Tes tanpa hasil tidak muncul di sini; penggabung memberinya NOT RUN.

Penandaan:  @pytest.mark.tc("TC-...")  -> Test Case sumber (ID dari workbook)
            @pytest.mark.supp("AUTO-...") -> tes tambahan di luar workbook
            @pytest.mark.tc("TC-...", status=False) -> hanya catatan, tidak memengaruhi status TC
            @pytest.mark.clarification("CR-01") -> perbedaan dokumen vs kode
            @pytest.mark.defect("DEF-001")      -> ID defect yang sudah dicatat
"""
from __future__ import annotations

import datetime as dt
import json
import re
import time
from pathlib import Path

import pytest

from common import registry
from common.settings import TESTING_ROOT, settings

RAW_DIR = TESTING_ROOT / "reports" / "raw"
TYPE_BY_DIR = {
    "unit": "Unit",
    "api": "API",
    "integration": "Integration",
    "appium": "Mobile UI",
    "web-ui": "Web UI",
    "e2e": "E2E",
}
MARKERS = [
    "tc(id, status=True): Test Case ID sumber dari workbook Excel",
    "supp(id): tes tambahan (AUTO-*) di luar workbook",
    "clarification(id): perbedaan dokumen vs kode (CR-xx)",
    "defect(id): ID defect terkait",
    "destructive: mengubah data; hanya jalan di host yang diizinkan",
    "needs_docker: butuh Docker CLI di komputer penguji",
    "needs_ml: butuh ML API aktif",
    "needs_device: butuh emulator/perangkat Android dan server Appium",
    "slow: tes lambat",
]
_TOKEN = re.compile(r"\b\d+\|[0-9a-f]{40}\b")
_BEARER = re.compile(r"(Bearer\s+)\S+", re.I)


def redact(text: str) -> str:
    text = _TOKEN.sub("<token>", str(text))
    text = _BEARER.sub(r"\1<token>", text)
    for secret in settings.secrets():
        text = text.replace(secret, "<redacted>")
    return text


def _test_type(item) -> str:
    try:
        rel = Path(str(item.fspath)).resolve().relative_to(TESTING_ROOT)
        return TYPE_BY_DIR.get(rel.parts[0], "Other")
    except ValueError:
        return "Other"


def _clean_reason(rep) -> str:
    longrepr = rep.longrepr
    reason = longrepr[2] if isinstance(longrepr, tuple) and len(longrepr) == 3 else str(longrepr)
    return re.sub(r"^Skipped:\s*", "", str(reason)).strip()


def _failure_text(rep) -> str:
    crash = getattr(getattr(rep, "longrepr", None), "reprcrash", None)
    message = getattr(crash, "message", None) or str(rep.longrepr)
    lines = [ln for ln in str(message).splitlines() if ln.strip()]
    return redact(" | ".join(lines[:4]))[:600]


def pytest_configure(config):
    for line in MARKERS:
        config.addinivalue_line("markers", line)
    config._mv_results = {}
    config._mv_started = dt.datetime.now().astimezone()


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    outcome = yield
    rep = outcome.get_result()
    store = item.config._mv_results
    if rep.when == "teardown":
        record = store.get(item.nodeid)
        if record and rep.failed:
            record["notes"] = (record.get("notes", "") + " Cleanup gagal: " + _failure_text(rep)).strip()
        return
    if rep.when == "setup" and not (rep.skipped or rep.failed):
        return
    if rep.when == "call" and item.nodeid in store:
        return

    if rep.passed:
        status, actual = "PASS", "Sesuai hasil yang diharapkan."
    elif rep.skipped:
        reason = _clean_reason(rep)
        status = "BLOCKED" if reason.upper().startswith("BLOCKED") else "SKIPPED"
        actual = redact(reason)
    else:
        status, actual = "FAIL", _failure_text(rep)

    tc_markers = [(m.args[0], m.kwargs.get("status", True)) for m in item.iter_markers("tc")]
    supp = [m.args[0] for m in item.iter_markers("supp")]
    clar = [m.args[0] for m in item.iter_markers("clarification")]
    defect = [m.args[0] for m in item.iter_markers("defect")]
    evidence = [str(v) for k, v in item.user_properties if k == "evidence"]
    doc = (getattr(item.function, "__doc__", "") or "").strip().splitlines()
    primary = tc_markers[0][0] if tc_markers else None
    meta = registry.case(primary) if primary else {}
    store[item.nodeid] = {
        "test_id": item.nodeid,
        "test_case_ids": [t for t, counts in tc_markers if counts],
        "note_for_case_ids": [t for t, counts in tc_markers if not counts],
        "supplementary_ids": supp,
        "test_scenario_id": meta.get("scenario", ""),
        "test_type": _test_type(item),
        "test_name": item.name,
        "preconditions": meta.get("preconditions", ""),
        "expected_result": meta.get("expected") or (doc[0] if doc else ""),
        "actual_result": actual,
        "execution_status": status,
        "execution_date": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
        "duration_s": round(rep.duration, 3),
        "environment": settings.environment,
        "defect_id": ", ".join(defect),
        "clarification": ", ".join(clar),
        "evidence_path": ", ".join(evidence),
        "notes": "",
        "tool": "pytest",
    }


def pytest_sessionfinish(session, exitstatus):
    results = list(session.config._mv_results.values())
    if not results:
        return
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    stamp = session.config._mv_started.strftime("%Y%m%d-%H%M%S")
    payload = {
        "schema": "myventory-results/1",
        "tool": "pytest",
        "environment": settings.environment,
        "started": session.config._mv_started.isoformat(timespec="seconds"),
        "finished": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
        "wall_clock_s": round(time.time() - session.config._mv_started.timestamp(), 2),
        "results": results,
    }
    (RAW_DIR / f"pytest-{stamp}.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
