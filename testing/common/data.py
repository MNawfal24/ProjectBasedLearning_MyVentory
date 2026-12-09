"""Penamaan data uji dan mekanisme pembersihan (cleanup)."""
from __future__ import annotations

import itertools
import secrets
from typing import Callable

RUN_ID = secrets.token_hex(3)
_counter = itertools.count(1)


def qa_name(prefix: str = "item") -> str:
    """Nama unik berawalan QA-<run>. Mudah dikenali dan dibersihkan."""
    return f"QA-{RUN_ID}-{prefix}-{next(_counter)}"


def qa_email(prefix: str = "staf") -> str:
    return f"qa-{RUN_ID}-{prefix}-{next(_counter)}@myventory.test"


def random_password() -> str:
    """Password acak sekali pakai (tidak ada password di source code)."""
    return "Qa1-" + secrets.token_urlsafe(10)


class Cleanup:
    """Tumpukan aksi pembersihan; dijalankan terbalik, kegagalan dicatat bukan ditelan."""

    def __init__(self):
        self._actions: list[tuple[str, Callable[[], object]]] = []
        self.errors: list[str] = []

    def add(self, label: str, action: Callable[[], object]) -> None:
        self._actions.append((label, action))

    def run(self) -> None:
        while self._actions:
            label, action = self._actions.pop()
            try:
                action()
            except Exception as exc:  # noqa: BLE001
                self.errors.append(f"{label}: {exc}")
