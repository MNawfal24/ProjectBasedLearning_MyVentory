"""Gabungkan hasil semua jenis pengujian menjadi satu laporan QA MyVentory.

Sumber (reports/raw/):
  pytest-*.json       dari plugin reporting.pytest_reporter (Unit, API, Integration, Mobile UI)
  cypress-*.xml       JUnit dari Cypress (judul tes memuat [TC-...])
  playwright-*.json   reporter JSON Playwright (judul tes memuat [TC-...])
  flutter-*.json      keluaran `flutter test --reporter json` (judul tes memuat [AUTO-...])

Keluaran (reports/): results.json, junit.xml, report.html, results.xlsx,
  dan salinan workbook asli yang terisi bila TC_WORKBOOK menunjuk ke berkasnya.
Test Case tanpa hasil selalu NOT RUN. Tidak ada status yang diisi otomatis.

Pemakaian: python -m reporting.merge_reports [--raw DIR] [--out DIR] [--strict]
"""
from __future__ import annotations

import argparse
import datetime as dt
import html
import json
import os
import re
import sys
import xml.etree.ElementTree as ET
from collections import Counter, OrderedDict, defaultdict
from pathlib import Path

from common import registry
from common.settings import TESTING_ROOT, settings

STATUSES = ["PASS", "FAIL", "BLOCKED", "SKIPPED", "NOT RUN"]
WORKBOOK_STATUS = {"PASS": "Passed", "FAIL": "Failed", "BLOCKED": "Blocked", "SKIPPED": "Not Run", "NOT RUN": "Not Run"}
TAG = re.compile(r"\[((?:TC|AUTO)-[A-Z0-9-]+)\]")
COLORS = {"PASS": "#1b7f3b", "FAIL": "#c0392b", "BLOCKED": "#d68910", "SKIPPED": "#7f8c8d", "NOT RUN": "#95a5a6"}


# ----------------------------------------------------------------- adapters
def read_pytest(path: Path) -> list[dict]:
    data = json.loads(path.read_text(encoding="utf-8"))
    return data.get("results", [])


def _junit_status(case: ET.Element) -> tuple[str, str]:
    for tag in ("failure", "error"):
        node = case.find(tag)
        if node is not None:
            return "FAIL", (node.get("message") or (node.text or "")).strip()[:600]
    node = case.find("skipped")
    if node is not None:
        reason = (node.get("message") or "").strip()
        return ("BLOCKED" if reason.upper().startswith("BLOCKED") else "SKIPPED"), reason
    return "PASS", "Sesuai hasil yang diharapkan."


def _from_tag(name: str) -> tuple[list[str], list[str]]:
    tags = TAG.findall(name)
    return [t for t in tags if t.startswith("TC-")], [t for t in tags if t.startswith("AUTO-")]


def read_blocked(raw_dir: Path) -> dict[str, str]:
    """cypress-blocked.json: {tags, reason} yang ditulis tugas logBlocked saat tes di-skip karena lingkungan."""
    file = raw_dir / "cypress-blocked.json"
    if not file.exists():
        return {}
    mapping: dict[str, str] = {}
    for item in json.loads(file.read_text(encoding="utf-8")):
        for tag in item.get("tags", []):
            mapping[tag] = item.get("reason", "BLOCKED")
    return mapping


def read_junit(path: Path, tool: str, test_type: str, blocked: dict[str, str] | None = None) -> list[dict]:
    root = ET.parse(path).getroot()
    stamp = dt.datetime.fromtimestamp(path.stat().st_mtime).astimezone().isoformat(timespec="seconds")
    rows = []
    for case in root.iter("testcase"):
        name = case.get("name", "")
        tcs, supp = _from_tag(name)
        status, actual = _junit_status(case)
        if status == "SKIPPED" and blocked and any(tag in blocked for tag in tcs + supp):
            status, actual = "BLOCKED", next(blocked[tag] for tag in tcs + supp if tag in blocked)
        rows.append(_row(f"{case.get('classname', '')}::{name}", tcs, supp, test_type, name, status, actual,
                         stamp, float(case.get("time") or 0), tool))
    return rows


def read_playwright(path: Path) -> list[dict]:
    data = json.loads(path.read_text(encoding="utf-8"))
    stamp = dt.datetime.fromtimestamp(path.stat().st_mtime).astimezone().isoformat(timespec="seconds")
    rows: list[dict] = []

    def walk(suite, trail):
        for spec in suite.get("specs", []):
            for test in spec.get("tests", []):
                results = test.get("results") or [{}]
                last = results[-1]
                state = last.get("status", "skipped")
                notes = " ".join(a.get("description", "") for a in test.get("annotations", []))
                if state == "passed":
                    status, actual = "PASS", "Sesuai hasil yang diharapkan."
                elif state in ("failed", "timedOut", "interrupted"):
                    status, actual = "FAIL", (last.get("error", {}).get("message") or state)[:600]
                else:
                    status = "BLOCKED" if notes.upper().startswith("BLOCKED") else "SKIPPED"
                    actual = notes or "dilewati"
                evidence = ", ".join(a.get("path", "") for a in last.get("attachments", []) if a.get("path"))
                tcs, supp = _from_tag(spec.get("title", ""))
                row = _row(f"{suite.get('file', '')}::{spec.get('title', '')}", tcs, supp, "E2E", spec.get("title", ""),
                           status, re.sub(r"\x1b\[[0-9;]*m", "", actual), stamp, (last.get("duration") or 0) / 1000, "playwright")
                row["evidence_path"] = evidence
                rows.append(row)
        for child in suite.get("suites", []):
            walk(child, trail + [suite.get("title", "")])

    for suite in data.get("suites", []):
        walk(suite, [])
    return rows


def read_flutter(path: Path) -> list[dict]:
    names, results, rows = {}, {}, []
    stamp = dt.datetime.fromtimestamp(path.stat().st_mtime).astimezone().isoformat(timespec="seconds")
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if event.get("type") == "testStart":
            names[event["test"]["id"]] = event["test"]["name"]
        elif event.get("type") == "testDone" and not event.get("hidden"):
            results[event["testID"]] = (event.get("result"), event.get("skipped"))
    for test_id, (result, skipped) in results.items():
        name = names.get(test_id, "")
        tcs, supp = _from_tag(name)
        status = "SKIPPED" if skipped else ("PASS" if result == "success" else "FAIL")
        rows.append(_row(f"flutter::{name}", tcs, supp, "Unit", name, status, "" if status == "PASS" else result or "", stamp, 0, "flutter"))
    return rows


def _row(test_id, tcs, supp, test_type, name, status, actual, stamp, duration, tool) -> dict:
    meta = registry.case(tcs[0]) if tcs else {}
    return {
        "test_id": test_id, "test_case_ids": tcs, "note_for_case_ids": [], "supplementary_ids": supp,
        "test_scenario_id": meta.get("scenario", ""), "test_type": test_type, "test_name": name,
        "preconditions": meta.get("preconditions", ""), "expected_result": meta.get("expected", ""),
        "actual_result": actual, "execution_status": status, "execution_date": stamp, "duration_s": round(duration, 3),
        "environment": settings.environment, "defect_id": "", "clarification": "", "evidence_path": "", "notes": "", "tool": tool,
    }


def load_raw(raw_dir: Path) -> list[dict]:
    rows: list[dict] = []
    blocked = read_blocked(raw_dir)
    for path in sorted(raw_dir.glob("*")):
        name = path.name
        try:
            if name.startswith("pytest-") and path.suffix == ".json":
                rows += read_pytest(path)
            elif name.startswith("cypress-") and path.suffix == ".xml":
                rows += read_junit(path, "cypress", "Web UI", blocked)
            elif name.startswith("playwright-") and path.suffix == ".json":
                rows += read_playwright(path)
            elif name.startswith("flutter-") and path.suffix == ".json":
                rows += read_flutter(path)
        except (ET.ParseError, ValueError, KeyError) as exc:
            print(f"PERINGATAN: gagal membaca {name}: {exc}", file=sys.stderr)
    latest: dict[tuple, dict] = {}
    for row in rows:  # eksekusi terbaru menang untuk tes yang sama
        key = (row["tool"], row["test_id"])
        if key not in latest or row["execution_date"] >= latest[key]["execution_date"]:
            latest[key] = row
    return list(latest.values())


# -------------------------------------------------------------- aggregation
def aggregate(statuses: list[str]) -> str:
    if not statuses:
        return "NOT RUN"
    if "FAIL" in statuses:
        return "FAIL"
    if "BLOCKED" in statuses:
        return "BLOCKED"
    if all(s == "PASS" for s in statuses):
        return "PASS"
    return "SKIPPED"


def build(rows: list[dict]) -> dict:
    reg = registry.load()
    by_tc: dict[str, list[dict]] = defaultdict(list)
    notes: dict[str, list[dict]] = defaultdict(list)
    supp_rows = []
    for row in rows:
        for tc in row["test_case_ids"]:
            by_tc[tc].append(row)
        for tc in row.get("note_for_case_ids", []):
            notes[tc].append(row)
        if row["supplementary_ids"] and not row["test_case_ids"]:
            supp_rows.append(row)
    cases = OrderedDict()
    for tc_id, meta in reg["cases"].items():
        results = by_tc.get(tc_id, [])
        status = aggregate([r["execution_status"] for r in results])
        failing = [r for r in results if r["execution_status"] != "PASS"] or results
        actual = " || ".join(f"[{r['tool']}] {r['actual_result']}" for r in failing)[:900] if results else ""
        extra = " | ".join(f"(catatan) {r['test_name']}: {r['actual_result']}" for r in notes.get(tc_id, [])
                           if r["execution_status"] != "PASS")
        cases[tc_id] = {
            "test_case_id": tc_id, "test_scenario_id": meta["scenario"], "test_type": ", ".join(sorted({r["test_type"] for r in results})) or "-",
            "test_name": meta["title"], "preconditions": meta["preconditions"], "expected_result": meta["expected"],
            "actual_result": (actual + (" || " + extra if extra else "")).strip(" |") if results else "",
            "execution_status": status,
            "execution_date": max((r["execution_date"] for r in results), default=""),
            "duration_s": round(sum(r["duration_s"] for r in results), 3),
            "environment": settings.environment if results else "",
            "defect_id": ", ".join(sorted({d for r in results for d in r["defect_id"].split(", ") if d})),
            "clarification": ", ".join(sorted({c for r in results + notes.get(tc_id, []) for c in r["clarification"].split(", ") if c})),
            "evidence_path": ", ".join(sorted({e for r in results for e in r["evidence_path"].split(", ") if e})),
            "automation_tools": ", ".join(sorted({r["tool"] for r in results})),
            "executed_tests": len(results),
        }
    counts = Counter(c["execution_status"] for c in cases.values())
    total = len(cases)
    executed = total - counts["NOT RUN"]
    by_type = defaultdict(Counter)
    for row in rows:
        by_type[row["test_type"]][row["execution_status"]] += 1
    by_scenario = defaultdict(Counter)
    for case in cases.values():
        by_scenario[case["test_scenario_id"]][case["execution_status"]] += 1
    defects = defaultdict(list)
    for case in cases.values():
        for d in filter(None, case["defect_id"].split(", ")):
            defects[d].append(case["test_case_id"])
    clar = defaultdict(list)
    for case in cases.values():
        if case["execution_status"] == "FAIL":
            for c in filter(None, case["clarification"].split(", ")):
                clar[c].append(case["test_case_id"])
    summary = {
        "total_test_cases": total, "passed": counts["PASS"], "failed": counts["FAIL"], "blocked": counts["BLOCKED"],
        "skipped": counts["SKIPPED"], "not_run": counts["NOT RUN"],
        "pass_rate_of_total_pct": round(100 * counts["PASS"] / total, 1) if total else 0.0,
        "pass_rate_of_executed_pct": round(100 * counts["PASS"] / executed, 1) if executed else None,
        "supplementary_tests": len(supp_rows),
        "supplementary_by_status": dict(Counter(r["execution_status"] for r in supp_rows)),
    }
    return {
        "schema": "myventory-qa-report/1", "generated_at": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
        "environment": settings.environment, "summary": summary,
        "by_test_type": {k: dict(v) for k, v in by_type.items()},
        "by_scenario": {k: dict(v) for k, v in by_scenario.items()},
        "defects": dict(defects), "open_clarifications_failing": dict(clar),
        "test_cases": list(cases.values()), "supplementary": supp_rows, "executions": rows,
    }


# ------------------------------------------------------------------ writers
def write_json(report: dict, out: Path) -> None:
    (out / "results.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")


def write_junit(report: dict, out: Path) -> None:
    suites = ET.Element("testsuites", name="MyVentory QA")
    groups: dict[str, list[dict]] = defaultdict(list)
    for case in report["test_cases"]:
        groups[case["test_scenario_id"]].append(case)
    for scenario, cases in groups.items():
        suite = ET.SubElement(suites, "testsuite", name=scenario, tests=str(len(cases)),
                              failures=str(sum(c["execution_status"] == "FAIL" for c in cases)),
                              skipped=str(sum(c["execution_status"] in ("BLOCKED", "SKIPPED", "NOT RUN") for c in cases)))
        for c in cases:
            node = ET.SubElement(suite, "testcase", classname=scenario, name=f"{c['test_case_id']} {c['test_name']}",
                                 time=str(c["duration_s"]))
            if c["execution_status"] == "FAIL":
                ET.SubElement(node, "failure", message=c["actual_result"][:300]).text = c["actual_result"]
            elif c["execution_status"] in ("BLOCKED", "SKIPPED", "NOT RUN"):
                ET.SubElement(node, "skipped", message=(c["execution_status"] + ": " + c["actual_result"])[:300])
    ET.indent(suites)
    ET.ElementTree(suites).write(out / "junit.xml", encoding="utf-8", xml_declaration=True)


def _badge(status: str) -> str:
    return f'<span class="b" style="background:{COLORS[status]}">{status}</span>'


def write_html(report: dict, out: Path) -> None:
    s = report["summary"]
    total = max(s["total_test_cases"], 1)
    bar = "".join(
        f'<div title="{name}: {value}" style="width:{100 * value / total:.2f}%;background:{COLORS[name]}"></div>'
        for name, value in (("PASS", s["passed"]), ("FAIL", s["failed"]), ("BLOCKED", s["blocked"]),
                            ("SKIPPED", s["skipped"]), ("NOT RUN", s["not_run"])) if value
    )
    cards = "".join(
        f'<div class="card"><div class="n" style="color:{COLORS[name]}">{value}</div><div>{label}</div></div>'
        for label, name, value in (("Passed", "PASS", s["passed"]), ("Failed", "FAIL", s["failed"]), ("Blocked", "BLOCKED", s["blocked"]),
                                   ("Skipped", "SKIPPED", s["skipped"]), ("Not Run", "NOT RUN", s["not_run"]))
    )
    rate = s["pass_rate_of_executed_pct"]
    type_rows = "".join(
        f"<tr><td>{html.escape(t)}</td>" + "".join(f"<td>{c.get(st, 0)}</td>" for st in STATUSES[:4]) + "</tr>"
        for t, c in sorted(report["by_test_type"].items())
    ) or '<tr><td colspan="5">Belum ada tes yang dieksekusi.</td></tr>'
    defect_rows = "".join(
        f"<tr><td>{html.escape(d)}</td><td>{html.escape(', '.join(v))}</td></tr>" for d, v in report["defects"].items()
    ) or '<tr><td colspan="2">Belum ada defect terdaftar.</td></tr>'
    clar_rows = "".join(
        f"<tr><td>{html.escape(c)}</td><td>{html.escape(', '.join(v))}</td></tr>"
        for c, v in report["open_clarifications_failing"].items()
    ) or '<tr><td colspan="2">Tidak ada.</td></tr>'
    case_rows = "".join(
        "<tr><td>{id}</td><td>{sc}</td><td>{ty}</td><td>{name}</td><td>{st}</td><td>{act}</td><td>{cr}</td><td>{ev}</td></tr>".format(
            id=html.escape(c["test_case_id"]), sc=html.escape(c["test_scenario_id"]), ty=html.escape(c["test_type"]),
            name=html.escape(c["test_name"]), st=_badge(c["execution_status"]), act=html.escape(c["actual_result"]),
            cr=html.escape(c["clarification"]),
            ev=" ".join(f'<a href="{html.escape(e)}">bukti</a>' for e in c["evidence_path"].split(", ") if e),
        )
        for c in report["test_cases"]
    )
    page = f"""<!doctype html><html lang="id"><head><meta charset="utf-8"><title>Laporan QA MyVentory</title>
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>
body{{font-family:system-ui,Segoe UI,Arial,sans-serif;margin:24px;color:#1c2833}}
h1{{margin:0 0 4px}} .sub{{color:#566573;margin-bottom:16px}}
.cards{{display:flex;gap:12px;flex-wrap:wrap;margin:12px 0}} .card{{border:1px solid #d5d8dc;border-radius:8px;padding:12px 18px;min-width:96px;text-align:center}}
.n{{font-size:28px;font-weight:700}} .bar{{display:flex;height:16px;border-radius:8px;overflow:hidden;background:#eaeded;margin:8px 0 16px}}
table{{border-collapse:collapse;width:100%;margin:8px 0 24px;font-size:13px}} th,td{{border:1px solid #d5d8dc;padding:6px 8px;text-align:left;vertical-align:top}}
th{{background:#1f3864;color:#fff}} .b{{color:#fff;border-radius:4px;padding:2px 8px;font-size:12px;white-space:nowrap}}
.wrap{{overflow-x:auto}}
</style></head><body>
<h1>Laporan QA MyVentory</h1>
<div class="sub">Dibuat {html.escape(report['generated_at'])} · Lingkungan: {html.escape(report['environment'])} · Test Case sumber: {s['total_test_cases']}</div>
<div class="bar">{bar}</div><div class="cards">{cards}
<div class="card"><div class="n">{'-' if rate is None else f'{rate}%'}</div><div>Pass rate (dari yang dieksekusi)</div></div>
<div class="card"><div class="n">{s['pass_rate_of_total_pct']}%</div><div>Pass rate (dari total)</div></div></div>
<p>Tes tambahan (AUTO-*): {s['supplementary_tests']} — {html.escape(json.dumps(s['supplementary_by_status']))}</p>
<h2>Hasil menurut jenis pengujian (jumlah eksekusi tes)</h2>
<table><tr><th>Jenis</th><th>PASS</th><th>FAIL</th><th>BLOCKED</th><th>SKIPPED</th></tr>{type_rows}</table>
<h2>Defect</h2><table><tr><th>Defect ID</th><th>Test Case</th></tr>{defect_rows}</table>
<h2>Perbedaan dokumen vs kode yang menyebabkan FAIL</h2><table><tr><th>CR</th><th>Test Case</th></tr>{clar_rows}</table>
<h2>Test Case</h2><div class="wrap"><table><tr><th>ID</th><th>Scenario</th><th>Jenis</th><th>Nama</th><th>Status</th><th>Hasil aktual</th><th>CR</th><th>Bukti</th></tr>{case_rows}</table></div>
</body></html>"""
    (out / "report.html").write_text(page, encoding="utf-8")


def write_xlsx(report: dict, out: Path) -> None:
    import openpyxl
    from openpyxl.styles import Alignment, Font, PatternFill

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Summary"
    for key, value in report["summary"].items():
        ws.append([key, json.dumps(value) if isinstance(value, dict) else value])
    ws.column_dimensions["A"].width = 32
    ws2 = wb.create_sheet("Test Cases")
    cols = ["test_case_id", "test_scenario_id", "test_type", "test_name", "preconditions", "expected_result", "actual_result",
            "execution_status", "execution_date", "duration_s", "environment", "defect_id", "evidence_path", "clarification", "automation_tools"]
    ws2.append(cols)
    for c in report["test_cases"]:
        ws2.append([c[k] for k in cols])
    fills = {"PASS": "D9EAD3", "FAIL": "F4CCCC", "BLOCKED": "FCE5CD", "SKIPPED": "EDEDED", "NOT RUN": "FFFFFF"}
    status_col = cols.index("execution_status") + 1
    for row in ws2.iter_rows(min_row=2):
        row[status_col - 1].fill = PatternFill("solid", fgColor=fills[row[status_col - 1].value])
        for cell in row:
            cell.alignment = Alignment(wrap_text=True, vertical="top")
    for cell in ws2[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="1F3864")
    ws2.freeze_panes = "B2"
    ws2.auto_filter.ref = ws2.dimensions
    for i, w in enumerate([18, 10, 14, 36, 36, 44, 50, 13, 22, 9, 12, 14, 30, 12, 18], 1):
        ws2.column_dimensions[openpyxl.utils.get_column_letter(i)].width = w
    ws3 = wb.create_sheet("Supplementary")
    ws3.append(["supplementary_ids", "test_type", "test_name", "execution_status", "actual_result", "execution_date", "duration_s"])
    for r in report["supplementary"]:
        ws3.append([", ".join(r["supplementary_ids"]), r["test_type"], r["test_name"], r["execution_status"], r["actual_result"],
                    r["execution_date"], r["duration_s"]])
    wb.save(out / "results.xlsx")


def fill_workbook(report: dict, out: Path) -> Path | None:
    """Isi kolom hasil pada SALINAN workbook asli. Kolom lain tidak disentuh."""
    import openpyxl

    path = os.getenv("TC_WORKBOOK", "")
    if not path or not Path(path).exists():
        return None
    wb = openpyxl.load_workbook(path)
    ws = wb["Test Case"]
    header = [c.value for c in ws[1]]
    col = {name: header.index(name) + 1 for name in
           ("Test Case ID", "Execution Status", "Actual Result", "Tester", "Execution Date", "Defect ID")}
    by_id = {c["test_case_id"]: c for c in report["test_cases"]}
    for row in range(2, ws.max_row + 1):
        case = by_id.get(ws.cell(row, col["Test Case ID"]).value)
        if not case or case["execution_status"] == "NOT RUN":
            continue
        ws.cell(row, col["Execution Status"]).value = WORKBOOK_STATUS[case["execution_status"]]
        note = "" if case["execution_status"] != "SKIPPED" else "[SKIPPED] "
        ws.cell(row, col["Actual Result"]).value = (note + case["actual_result"])[:900]
        ws.cell(row, col["Tester"]).value = "Otomatis: " + case["automation_tools"]
        ws.cell(row, col["Execution Date"]).value = case["execution_date"][:10]
        if case["defect_id"]:
            ws.cell(row, col["Defect ID"]).value = case["defect_id"]
    target = out / (Path(path).stem + "_hasil.xlsx")
    wb.save(target)
    return target


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--raw", default=str(TESTING_ROOT / "reports" / "raw"))
    parser.add_argument("--out", default=str(TESTING_ROOT / "reports"))
    parser.add_argument("--strict", action="store_true", help="exit 1 bila ada Test Case FAIL")
    args = parser.parse_args(argv)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    report = build(load_raw(Path(args.raw)))
    write_json(report, out)
    write_junit(report, out)
    write_html(report, out)
    write_xlsx(report, out)
    filled = fill_workbook(report, out)
    s = report["summary"]
    print(f"Test Case: {s['total_test_cases']} | PASS {s['passed']} | FAIL {s['failed']} | BLOCKED {s['blocked']} | "
          f"SKIPPED {s['skipped']} | NOT RUN {s['not_run']}")
    print(f"Laporan: {out / 'report.html'}")
    if filled:
        print(f"Workbook terisi: {filled}")
    return 1 if (args.strict and s["failed"]) else 0


if __name__ == "__main__":
    sys.exit(main())
