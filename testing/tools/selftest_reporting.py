"""Uji mandiri sistem pelaporan (tanpa pytest/jaringan): data tiruan -> penggabung -> HTML/JSON/JUnit/XLSX.

Jalankan:  python tools/selftest_reporting.py [path-workbook-asli.xlsx]
Data di sini TIRUAN dan hanya untuk menguji alat pelaporan; tidak dihitung sebagai hasil pengujian MyVentory.
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from reporting import merge_reports  # noqa: E402


def row(**kw):
    base = {"test_id": kw["test_name"], "test_case_ids": [], "note_for_case_ids": [], "supplementary_ids": [], "test_scenario_id": "",
            "test_type": "API", "preconditions": "", "expected_result": "", "actual_result": "", "execution_status": "PASS",
            "execution_date": "2026-12-06T10:00:00+07:00", "duration_s": 0.5, "environment": "selftest", "defect_id": "",
            "clarification": "", "evidence_path": "", "notes": "", "tool": "pytest"}
    base.update(kw)
    return base


def main() -> int:
    workbook = sys.argv[1] if len(sys.argv) > 1 else ""
    with tempfile.TemporaryDirectory() as tmp:
        raw, out = Path(tmp) / "raw", Path(tmp) / "out"
        raw.mkdir()
        (raw / "pytest-1.json").write_text(json.dumps({"results": [
            row(test_name="a", test_case_ids=["TC-API-SYS-001"], execution_status="PASS"),
            row(test_name="b", test_case_ids=["TC-API-SYS-002"], execution_status="PASS"),
            row(test_name="c", test_case_ids=["TC-API-SYS-002"], execution_status="BLOCKED", actual_result="BLOCKED: ML kosong"),
            row(test_name="d", test_case_ids=["TC-WEB-ROLE-003"], execution_status="FAIL", actual_result="HTTP 201, seharusnya 403",
                clarification="CR-01", defect_id="DEF-001", evidence_path="reports/evidence/x.png"),
            row(test_name="e", test_case_ids=["TC-API-SYS-003"], execution_status="SKIPPED", actual_result="dilewati"),
            row(test_name="f", supplementary_ids=["AUTO-UNIT-STOCK-001"], test_type="Unit", execution_status="PASS"),
        ]}), encoding="utf-8")
        (raw / "cypress-abc.xml").write_text(
            '<testsuites><testsuite name="s"><testcase classname="auth" name="[TC-WEB-AUTH-001] login" time="2.1"/>'
            '<testcase classname="auth" name="[TC-WEB-AUTH-002] salah"><failure message="tidak tampil"/></testcase>'
            '<testcase classname="p" name="[TC-WEB-PROD-003] tambah"><skipped/></testcase></testsuite></testsuites>', encoding="utf-8")
        (raw / "cypress-blocked.json").write_text(json.dumps([{"tags": ["TC-WEB-PROD-003"], "reason": "BLOCKED: E2E_ALLOW_DESTRUCTIVE belum 1"}]), encoding="utf-8")
        (raw / "playwright-results.json").write_text(json.dumps({"suites": [{"file": "x.spec.ts", "specs": [
            {"title": "[TC-WEB-DASH-004] perubahan", "tests": [{"annotations": [], "results": [{"status": "passed", "duration": 1200}]}]}]}]}), encoding="utf-8")
        if workbook:
            os.environ["TC_WORKBOOK"] = workbook
        rc = merge_reports.main(["--raw", str(raw), "--out", str(out)])
        report = json.loads((out / "results.json").read_text(encoding="utf-8"))
        cases = {c["test_case_id"]: c for c in report["test_cases"]}
        s = report["summary"]
        checks = {
            "71 TC sumber dipertahankan": s["total_test_cases"] == 71,
            "TC lulus -> PASS": cases["TC-API-SYS-001"]["execution_status"] == "PASS",
            "PASS+BLOCKED -> BLOCKED": cases["TC-API-SYS-002"]["execution_status"] == "BLOCKED",
            "gagal -> FAIL + CR + defect": cases["TC-WEB-ROLE-003"]["execution_status"] == "FAIL" and cases["TC-WEB-ROLE-003"]["clarification"] == "CR-01"
            and cases["TC-WEB-ROLE-003"]["defect_id"] == "DEF-001",
            "skip -> SKIPPED": cases["TC-API-SYS-003"]["execution_status"] == "SKIPPED",
            "Cypress PASS/FAIL": cases["TC-WEB-AUTH-001"]["execution_status"] == "PASS" and cases["TC-WEB-AUTH-002"]["execution_status"] == "FAIL",
            "Cypress skip + blocked.json -> BLOCKED": cases["TC-WEB-PROD-003"]["execution_status"] == "BLOCKED",
            "Playwright PASS": cases["TC-WEB-DASH-004"]["execution_status"] == "PASS",
            "TC tanpa hasil -> NOT RUN": cases["TC-API-PRED-001"]["execution_status"] == "NOT RUN",
            "tes suplemen terpisah": s["supplementary_tests"] == 1,
            "ringkasan: 3 PASS 2 FAIL 2 BLOCKED 1 SKIPPED": (s["passed"], s["failed"], s["blocked"], s["skipped"]) == (3, 2, 2, 1) or
            (s["passed"], s["failed"], s["blocked"], s["skipped"]) == (3, 2, 2, 1),
            "NOT RUN = 71 - 8": s["not_run"] == 71 - 8,
            "report.html/json/junit/xlsx ada": all((out / f).exists() for f in ("report.html", "results.json", "junit.xml", "results.xlsx")),
        }
        junit = ET.parse(out / "junit.xml").getroot()
        checks["junit.xml valid, 71 testcase"] = len(list(junit.iter("testcase"))) == 71
        if workbook:
            import openpyxl
            filled = next(out.glob("*_hasil.xlsx"), None)
            checks["workbook salinan terisi"] = filled is not None
            if filled:
                wb = openpyxl.load_workbook(filled)
                ws = wb["Test Case"]
                src = openpyxl.load_workbook(workbook)["Test Case"]
                checks["validasi data & conditional formatting dipertahankan"] = (
                    len(ws.data_validations.dataValidation) == len(src.data_validations.dataValidation)
                    and len(ws.conditional_formatting) == len(src.conditional_formatting))
                header = [c.value for c in ws[1]]
                col = header.index("Execution Status") + 1
                status = {r[0].value: r[col - 1].value for r in ws.iter_rows(min_row=2)}
                checks["status workbook: Passed/Failed/Blocked/Not Run"] = (
                    status["TC-API-SYS-001"] == "Passed" and status["TC-WEB-ROLE-003"] == "Failed"
                    and status["TC-API-SYS-002"] == "Blocked" and status["TC-API-PRED-001"] == "Not Run")
        bad = [k for k, v in checks.items() if not v]
        for name, ok in checks.items():
            print(("OK   " if ok else "GAGAL"), name)
        print("Ringkasan tiruan:", {k: s[k] for k in ("passed", "failed", "blocked", "skipped", "not_run")})
        return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
