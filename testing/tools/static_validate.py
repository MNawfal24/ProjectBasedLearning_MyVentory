"""Pemeriksaan STATIS folder testing/: sintaks, import lokal, penanda TC, konfigurasi, dan kredensial hardcoded.

Pemeriksaan ini TIDAK menjalankan tes dan tidak membuktikan tes lulus. Jalankan:  python tools/static_validate.py
"""
from __future__ import annotations

import ast
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
registry = json.loads((ROOT / "docs" / "tc_registry.json").read_text(encoding="utf-8"))["cases"]
problems: list[str] = []
notes: list[str] = []
SKIP_DIRS = {"node_modules", "__pycache__", "reports"}


def files(*suffixes):
    return [p for p in ROOT.rglob("*") if p.suffix in suffixes and not (set(p.relative_to(ROOT).parts) & SKIP_DIRS)]


def check_python():
    count = 0
    tests = 0
    tc_ids: set[str] = set()
    module_names: dict[str, set[str]] = {}
    local_roots = {"common", "reporting", "pages", "config", "conftest_helpers"}
    for path in files(".py"):
        source = path.read_text(encoding="utf-8")
        try:
            tree = ast.parse(source, filename=str(path))
        except SyntaxError as exc:
            problems.append(f"SYNTAX {path.relative_to(ROOT)}: {exc}")
            continue
        count += 1
        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef) and node.name.startswith("test_") and path.name.startswith("test_"):
                tests += 1
        for m in re.finditer(r'pytest\.mark\.tc\(\s*"(TC-[A-Z0-9-]+)"', source):
            tc_ids.add(m.group(1))
            if m.group(1) not in registry:
                problems.append(f"TC tidak ada di workbook: {m.group(1)} ({path.relative_to(ROOT)})")
        # import lokal: nama yang diimpor harus ada di modul tujuan
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.module and node.module.split(".")[0] in local_roots:
                package = ROOT / node.module.replace(".", "/")
                if package.is_dir():  # 'from common import registry' -> submodul
                    for alias in node.names:
                        if not (package / f"{alias.name}.py").exists() and alias.name not in {"settings"}:
                            init = package / "__init__.py"
                            if alias.name not in (init.read_text(encoding="utf-8") if init.exists() else ""):
                                problems.append(f"IMPORT submodul '{alias.name}' tidak ada di {package.relative_to(ROOT)} ({path.relative_to(ROOT)})")
                    continue
                target = ROOT / (node.module.replace(".", "/") + ".py")
                alt = ROOT / "appium" / (node.module.replace(".", "/") + ".py")
                alt2 = ROOT / "api" / "backend-api" / (node.module.replace(".", "/") + ".py")
                found = next((t for t in (target, alt, alt2) if t.exists()), None)
                if found is None:
                    problems.append(f"IMPORT modul tidak ditemukan: {node.module} di {path.relative_to(ROOT)}")
                    continue
                if found not in module_names:
                    mod_tree = ast.parse(found.read_text(encoding="utf-8"))
                    module_names[found] = {n.name for n in ast.walk(mod_tree) if isinstance(n, (ast.FunctionDef, ast.ClassDef))} | {
                        t.id for n in ast.walk(mod_tree) if isinstance(n, ast.Assign) for t in n.targets if isinstance(t, ast.Name)}
                for alias in node.names:
                    if alias.name not in module_names[found] and alias.name != "*":
                        problems.append(f"IMPORT nama '{alias.name}' tidak ada di {found.relative_to(ROOT)} (dipakai {path.relative_to(ROOT)})")
    notes.append(f"Python: {count} berkas dikompilasi, {tests} fungsi tes terdeteksi (belum termasuk ekspansi parametrize).")
    notes.append(f"Python: {len(tc_ids)} Test Case ID unik bertanda @pytest.mark.tc.")


def check_js():
    node = shutil.which("node")
    if not node:
        notes.append("Node.js tidak ditemukan: pemeriksaan sintaks JS/TS dilewati.")
        return
    checked = 0
    for path in files(".js", ".ts"):
        rel = path.relative_to(ROOT)
        if path.name == "cypress.config.js":
            cmd = [node, "--check", str(path)]
        elif path.suffix == ".ts":
            cmd = [node, "--experimental-strip-types", "--check", str(path)]
        else:
            cmd = [node, "--experimental-default-type=module", "--check", str(path)]
        result = subprocess.run(cmd, capture_output=True, text=True)
        checked += 1
        if result.returncode != 0:
            problems.append(f"SYNTAX {rel}: {result.stderr.strip().splitlines()[0] if result.stderr else 'gagal'}")
    notes.append(f"JS/TS: {checked} berkas diperiksa sintaksnya dengan Node.")


def check_json_yaml():
    for path in files(".json"):
        try:
            json.loads(path.read_text(encoding="utf-8"))
        except ValueError as exc:
            problems.append(f"JSON tidak valid {path.relative_to(ROOT)}: {exc}")
    try:
        import yaml
    except ImportError:
        notes.append("PyYAML tidak terpasang: validasi docker-compose.qa.yml dilewati.")
        return
    for path in files(".yml", ".yaml"):
        try:
            yaml.safe_load(path.read_text(encoding="utf-8"))
        except Exception as exc:  # noqa: BLE001
            problems.append(f"YAML tidak valid {path.relative_to(ROOT)}: {exc}")


def check_env_and_secrets():
    env_text = (ROOT / ".env.example").read_text(encoding="utf-8") + (ROOT / ".env.e2e.example").read_text(encoding="utf-8")
    used = set()
    for path in files(".py", ".js", ".ts"):
        text = path.read_text(encoding="utf-8")
        used |= set(re.findall(r"os\.getenv\(\s*\"([A-Z0-9_]+)\"", text)) | set(re.findall(r"process\.env\.([A-Z0-9_]+)", text))
    missing = sorted(v for v in used if v not in env_text)
    if missing:
        problems.append(f"Variabel environment dipakai tetapi tidak ada di .env.example: {missing}")
    notes.append(f"Environment: {len(used)} variabel dipakai kode; semuanya terdokumentasi di .env.example/.env.e2e.example." if not missing else "")
    pattern = re.compile(r"(password|passwd|secret|token)\s*[:=]\s*[\"'][^\"'${}]{6,}[\"']", re.I)
    allowed = {"salah", "Abcd1234", "1234567", "pendek", "Qa1-", "Bearer", "bukan-token", "x"}
    for path in files(".py", ".js", ".ts"):
        for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            m = pattern.search(line)
            if m and not any(a in line for a in allowed):
                problems.append(f"Kemungkinan kredensial hardcoded {path.relative_to(ROOT)}:{n}: {line.strip()[:80]}")
    gi = (ROOT / ".gitignore").read_text(encoding="utf-8")
    for needed in (".env", "node_modules/", "reports/raw/*"):
        if needed not in gi:
            problems.append(f".gitignore tidak memuat {needed}")


def check_structure():
    required = ["unit/backend", "unit/mobile", "web-ui/cypress/e2e", "web-ui/cypress/fixtures", "web-ui/cypress/support", "appium/tests", "appium/pages",
                "appium/config", "integration/backend-database", "integration/backend-ml", "integration/web-backend", "integration/mobile-backend",
                "api/backend-api", "api/ml-api", "api/collections", "e2e/tests", "e2e/scripts", "e2e/docs", "reports", "docs"]
    for rel in required:
        if not (ROOT / rel).is_dir():
            problems.append(f"Folder wajib tidak ada: {rel}")
    for rel in ("requirements.txt", "README.md", ".env.example", ".env.e2e.example", ".gitignore", "pytest.ini", "docker-compose.qa.yml"):
        if not (ROOT / rel).exists():
            problems.append(f"Berkas wajib tidak ada: {rel}")


if __name__ == "__main__":
    for step in (check_structure, check_python, check_js, check_json_yaml, check_env_and_secrets):
        step()
    for n in notes:
        if n:
            print("INFO ", n)
    if problems:
        print(f"\n{len(problems)} MASALAH:")
        for p in problems:
            print(" -", p)
        sys.exit(1)
    print("\nPemeriksaan statis: tidak ada masalah. (Ini bukan bukti bahwa tes lulus.)")
