"""Unit Testing (alat pelaporan): menjalankan uji mandiri penggabung laporan dengan data tiruan."""
from __future__ import annotations

import os
import subprocess
import sys

import pytest

from common.settings import TESTING_ROOT


@pytest.mark.supp("AUTO-UNIT-TOOL-001")
def test_report_merger_selftest_passes():
    """Penggabung laporan: status, agregasi, NOT RUN, BLOCKED Cypress, dan keluaran HTML/JSON/JUnit/XLSX benar."""
    env = {**os.environ}
    workbook = env.get("TC_WORKBOOK", "")
    args = [sys.executable, str(TESTING_ROOT / "tools" / "selftest_reporting.py")] + ([workbook] if workbook else [])
    result = subprocess.run(args, capture_output=True, text=True, cwd=TESTING_ROOT)
    assert result.returncode == 0, result.stdout[-1500:] + result.stderr[-500:]
