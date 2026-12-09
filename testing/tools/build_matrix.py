"""Pindai seluruh tes di folder testing/ dan bangun Coverage Matrix + peta otomasi yang JUJUR.

Status otomasi dihitung dari tes yang benar-benar ada (penanda @pytest.mark.tc / judul [TC-...]), bukan dari rencana.
IMPLEMENTED berarti skrip ada dan lolos pemeriksaan statis; BUKAN berarti tes sudah lulus (lihat Execution Status).

Pemakaian: python tools/build_matrix.py
Keluaran : docs/COVERAGE-MATRIX.xlsx, docs/automation-map.json
"""
from __future__ import annotations

import json
import re
from collections import Counter, defaultdict
from pathlib import Path

import openpyxl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
registry = json.loads((DOCS / "tc_registry.json").read_text(encoding="utf-8"))
plan = json.loads((DOCS / "automation-plan.json").read_text(encoding="utf-8"))

TOOL_BY_TOP = {"unit": ("Unit", "pytest"), "api": ("API", "pytest"), "integration": ("Integration", "pytest"),
               "appium": ("Mobile UI", "Appium"), "web-ui": ("Web UI", "Cypress"), "e2e": ("E2E", "Playwright")}
PY_TC = re.compile(r'pytest\.mark\.tc\(\s*"(TC-[A-Z0-9-]+)"(?P<rest>[^)]*)\)')
PY_SUPP = re.compile(r'pytest\.mark\.supp\(\s*"(AUTO-[A-Z0-9-]+)"')
JS_TAG = re.compile(r"\[((?:TC|AUTO)-[A-Z0-9-]+)\]")

LIMITATIONS = {
    "TC-WEB-PROD-005": "UI tidak menyediakan kontrol hapus produk (CR-06). Tes UI menegaskan expected result dan akan FAIL; hapus di server diuji lewat API.",
    "TC-WEB-SALES-003": "Sebagian: outlet/produk tidak dapat dikosongkan di UI (select selalu terisi). Kasus itu diuji di tes API TC-WEB-SALES-003.",
    "TC-WEB-ROLE-004": "Staf tidak memiliki akses web sama sekali; yang dapat diuji: login web staf ditolak dan fungsi admin ditolak server.",
    "TC-MOB-FORECAST-002": "Parameter outlet pada request forecast dibuktikan tidak langsung (data per outlet); bukti langsung butuh proxy/log.",
    "TC-MOB-FORECAST-003": "Butuh Docker CLI untuk mematikan ML API. Bagian Retry diperkirakan FAIL (CR-02).",
    "TC-API-SYS-002": "Bagian 503 butuh instans ML tanpa artefak (profil Compose 'noartifact', ML_API_EMPTY_URL).",
    "TC-INT-ML-001": "Butuh ML API stack QA (port dipublikasikan oleh override QA) untuk membaca telemetri.",
}


def scan() -> tuple[dict, dict]:
    tc: dict[str, list[dict]] = defaultdict(list)
    supp: dict[str, list[dict]] = defaultdict(list)
    for top, (category, tool) in TOOL_BY_TOP.items():
        base = ROOT / top
        if not base.exists():
            continue
        for path in sorted(base.rglob("*")):
            if path.suffix not in {".py", ".js", ".ts", ".dart"} or "node_modules" in path.parts or path.name == "conftest.py":
                continue
            text = path.read_text(encoding="utf-8")
            rel = path.relative_to(ROOT).as_posix()
            if path.suffix == ".py":
                for m in PY_TC.finditer(text):
                    counts = "status=False" not in m.group("rest")
                    tc[m.group(1)].append({"category": category, "tool": tool, "file": rel, "counts": counts})
                for m in PY_SUPP.finditer(text):
                    supp[m.group(1)].append({"category": category, "tool": tool, "file": rel})
            else:
                tool_name = "flutter test" if path.suffix == ".dart" else tool
                for m in JS_TAG.finditer(text):
                    bucket = tc if m.group(1).startswith("TC-") else supp
                    bucket[m.group(1)].append({"category": category, "tool": tool_name, "file": rel, "counts": True})
    return tc, supp


def main() -> None:
    tc, supp = scan()
    rows, unknown = [], sorted(set(tc) - set(registry["cases"]))
    for tc_id, meta in registry["cases"].items():
        found = tc.get(tc_id, [])
        counted = [f for f in found if f["counts"]]
        tools = sorted({f["tool"] for f in found})
        files = sorted({f["file"] for f in found})
        p = plan.get(tc_id, {})
        status = "IMPLEMENTED" if counted else "NOT AUTOMATED"
        if counted and p.get("planned_status") == "PLANNED-PARTIAL":
            status = "IMPLEMENTED (butuh Docker/ML)"
        rows.append({
            "id": tc_id, "scenario": meta["scenario"], "platform": meta["platform"], "title": meta["title"], "priority": meta["priority"],
            "primary": p.get("primary", ""), "secondary": p.get("secondary", ""), "tools": ", ".join(tools), "files": "; ".join(files),
            "tests": len(found), "status": status, "execution": "NOT RUN", "clarification": p.get("clarification", ""),
            "note": " ".join(x for x in (p.get("note", ""), LIMITATIONS.get(tc_id, "")) if x),
        })
    by_category = Counter(f["category"] for items in tc.values() for f in items)
    supp_by_category = Counter(f["category"] for items in supp.values() for f in items)
    automation = {
        "schema": "myventory-automation-map/1",
        "test_cases": {r["id"]: {k: r[k] for k in ("tools", "files", "tests", "status", "clarification")} for r in rows},
        "tc_tagged_tests_by_category": dict(by_category), "supplementary_tests_by_category": dict(supp_by_category),
        "supplementary_ids": {k: sorted({f["file"] for f in v}) for k, v in sorted(supp.items())},
        "unknown_tc_tags": unknown,
    }
    (DOCS / "automation-map.json").write_text(json.dumps(automation, ensure_ascii=False, indent=2), encoding="utf-8")

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Coverage Matrix"
    header = ["Test Case ID", "Test Scenario ID", "Platform", "Test Case Title", "Priority", "Testing Category (Primary)", "Secondary Categories",
              "Automation Tools (actual)", "Test Files (actual)", "Automated Tests", "Automation Status", "Execution Status", "Clarification", "Notes / Limitations"]
    ws.append(header)
    for r in rows:
        ws.append([r["id"], r["scenario"], r["platform"], r["title"], r["priority"], r["primary"], r["secondary"], r["tools"], r["files"],
                   r["tests"], r["status"], r["execution"], r["clarification"], r["note"]])
    fill = PatternFill("solid", fgColor="1F3864")
    thin = Side(style="thin", color="BFBFBF")
    for cell in ws[1]:
        cell.font, cell.fill = Font(bold=True, color="FFFFFF"), fill
        cell.alignment = Alignment(wrap_text=True, vertical="center")
    for row in ws.iter_rows(min_row=2):
        for cell in row:
            cell.alignment, cell.border = Alignment(wrap_text=True, vertical="top"), Border(top=thin, bottom=thin, left=thin, right=thin)
    for i, w in enumerate([18, 10, 12, 38, 9, 16, 20, 18, 60, 10, 22, 13, 13, 60], 1):
        ws.column_dimensions[get_column_letter(i)].width = w
    ws.freeze_panes, ws.auto_filter.ref = "C2", ws.dimensions
    last = len(rows) + 1

    sm = wb.create_sheet("Summary")
    sm.append(["Ringkasan (dihitung dari sheet Coverage Matrix)"]); sm["A1"].font = Font(bold=True, size=13)
    sm.append([]); sm.append(["Total Test Case", f"=COUNTA('Coverage Matrix'!A2:A{last})"]); sm.append(["Total Test Scenario", len(registry["scenarios"])])
    sm.append([]); sm.append(["Kategori utama", "Jumlah TC"])
    for c in ("Unit", "Web UI", "Mobile UI", "Integration", "API", "E2E"):
        sm.append([c, f"=COUNTIF('Coverage Matrix'!F2:F{last},\"{c}\")"])
    sm.append([]); sm.append(["Status otomasi", "Jumlah TC"])
    for s in ("IMPLEMENTED", "IMPLEMENTED (butuh Docker/ML)", "NOT AUTOMATED"):
        sm.append([s, f"=COUNTIF('Coverage Matrix'!K2:K{last},\"{s}\")"])
    sm.append([]); sm.append(["Status eksekusi", "Jumlah TC"])
    for s in ("PASS", "FAIL", "BLOCKED", "SKIPPED", "NOT RUN"):
        sm.append([s, f"=COUNTIF('Coverage Matrix'!L2:L{last},\"{s}\")"])
    sm.append([]); sm.append(["TC dengan klarifikasi", f"=COUNTIF('Coverage Matrix'!M2:M{last},\"CR-*\")"])
    sm.append([]); sm.append(["Tes tambahan (AUTO-*) menurut kategori", "Jumlah ID"])
    for c in ("Unit", "API", "Integration", "Web UI", "Mobile UI", "E2E"):
        sm.append([c, sum(1 for v in supp.values() if any(f["category"] == c for f in v))])
    sm.column_dimensions["A"].width, sm.column_dimensions["B"].width = 40, 22

    cl = wb.create_sheet("Clarifications")
    cl.append(["ID", "Ringkasan", "Sumber perbedaan", "Test case terdampak", "Keputusan dibutuhkan", "Status"])
    for item in json.loads((DOCS / "clarifications.json").read_text(encoding="utf-8")):
        cl.append([item["id"], item["summary"], item["source"], item["cases"], item["decision"], "OPEN"])
    for i, w in enumerate([8, 48, 56, 40, 70, 10], 1):
        cl.column_dimensions[get_column_letter(i)].width = w
    for cell in cl[1]:
        cell.font, cell.fill = Font(bold=True, color="FFFFFF"), fill
    for row in cl.iter_rows(min_row=2):
        for cell in row:
            cell.alignment = Alignment(wrap_text=True, vertical="top")
    wb.save(DOCS / "COVERAGE-MATRIX.xlsx")

    implemented = sum(1 for r in rows if r["status"].startswith("IMPLEMENTED"))
    print(f"Test Case sumber: {len(rows)} | terotomasi: {implemented} | belum: {len(rows) - implemented}")
    print("Tes bertanda TC per kategori:", dict(by_category))
    print("ID tes tambahan (AUTO) per kategori:", {c: sum(1 for v in supp.values() if any(f['category'] == c for f in v)) for c in supp_by_category})
    if unknown:
        print("PERINGATAN: tag TC tidak ada di workbook:", unknown)
    for r in rows:
        if r["status"] == "NOT AUTOMATED":
            print("  belum diotomasi:", r["id"])


if __name__ == "__main__":
    main()
