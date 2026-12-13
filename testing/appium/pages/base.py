"""Dasar Page Object: membaca pohon aksesibilitas (accessibility tree) Flutter.

Flutter mengekspos Text/Button lewat label semantik (content-desc) dan field teks sebagai android.widget.EditText.
Tidak ada accessibility ID atau Key khusus di aplikasi; semua locator memakai TEKS yang ditemukan di kode Dart.
"""
from __future__ import annotations

import re
import time
import xml.etree.ElementTree as ET

from appium.webdriver.common.appiumby import AppiumBy

EDIT_TEXT = "android.widget.EditText"
BUTTON = "android.widget.Button"
_BOUNDS = re.compile(r"\[(\d+),(\d+)\]\[(\d+),(\d+)\]")


def xpath_literal(value: str) -> str:
    if '"' not in value:
        return f'"{value}"'
    return "concat(" + ", '\"', ".join(f'"{part}"' for part in value.split('"')) + ")"


class Snapshot:
    """Salinan pohon UI pada satu waktu (dari page_source) untuk pembacaan teks."""

    def __init__(self, xml: str):
        self.root = ET.fromstring(xml)
        self.parent = {child: parent for parent in self.root.iter() for child in parent}

    @staticmethod
    def lines_of(node) -> list[str]:
        out: list[str] = []
        for attr in ("content-desc", "text"):
            for line in (node.get(attr) or "").splitlines():
                line = line.strip()
                if line:
                    out.append(line)
        return out

    def lines(self) -> list[str]:
        """Seluruh baris teks pada layar menurut urutan dokumen."""
        result: list[str] = []
        for node in self.root.iter():
            for line in self.lines_of(node):
                if not result or result[-1] != line:
                    result.append(line)
        return result

    def subtree_lines(self, node) -> list[str]:
        out: list[str] = []
        for n in node.iter():
            out += self.lines_of(n)
        return out

    @staticmethod
    def bounds(node):
        match = _BOUNDS.search(node.get("bounds") or "")
        return tuple(int(v) for v in match.groups()) if match else None

    def nodes_with_line(self, predicate):
        return [n for n in self.root.iter() if any(predicate(line) for line in self.lines_of(n))]

    def ancestors(self, node, limit=5):
        current = node
        for _ in range(limit):
            yield current
            current = self.parent.get(current)
            if current is None:
                return


class Screen:
    def __init__(self, driver, timeout: float = 20):
        self.driver = driver
        self.timeout = timeout

    # ------------------------------------------------------------ membaca
    def snap(self) -> Snapshot:
        return Snapshot(self.driver.page_source)

    def lines(self) -> list[str]:
        return self.snap().lines()

    def has(self, text: str, exact: bool = True) -> bool:
        return any((line == text) if exact else (text in line) for line in self.lines())

    def has_matching(self, pattern: str) -> str | None:
        regex = re.compile(pattern)
        return next((line for line in self.lines() if regex.search(line)), None)

    def value_after(self, label: str) -> str | None:
        lines = self.lines()
        if label in lines:
            index = lines.index(label)
            return lines[index + 1] if index + 1 < len(lines) else None
        return None

    # --------------------------------------------------------------- waktu
    def wait_until(self, predicate, timeout: float | None = None, message: str = "kondisi tidak tercapai", interval: float = 0.6):
        limit = timeout if timeout is not None else self.timeout
        end = time.time() + limit
        error = None
        while time.time() < end:
            try:
                result = predicate()
                if result:
                    return result
            except Exception as exc:  # noqa: BLE001 - elemen bisa belum ada; coba lagi
                error = exc
            time.sleep(interval)
        raise AssertionError(f"{message} (timeout {limit:.0f} dtk)" + (f": {type(error).__name__}" if error else ""))

    def wait_for(self, text: str, exact: bool = True, timeout: float | None = None):
        return self.wait_until(lambda: self.has(text, exact), timeout, f"teks '{text}' tidak muncul")

    def wait_gone(self, text: str, exact: bool = True, timeout: float | None = None):
        return self.wait_until(lambda: not self.has(text, exact), timeout, f"teks '{text}' masih tampil")

    # -------------------------------------------------------------- elemen
    def elements(self, text: str, exact: bool = True, clazz: str | None = None):
        tag = clazz or "*"
        q = xpath_literal(text)
        cond = f"@content-desc={q} or @text={q}" if exact else f"contains(@content-desc,{q}) or contains(@text,{q})"
        return self.driver.find_elements(AppiumBy.XPATH, f"//{tag}[{cond}]")

    def tap(self, text: str, exact: bool = True, clazz: str | None = None, pick: str = "first", timeout: float | None = None):
        """pick: first | lowest (y terbesar, mis. bottom nav) | highest (y terkecil) | last."""
        found = self.wait_until(lambda: self.elements(text, exact, clazz), timeout, f"elemen '{text}' tidak ditemukan")
        if pick == "lowest":
            element = max(found, key=lambda e: e.rect["y"])
        elif pick == "highest":
            element = min(found, key=lambda e: e.rect["y"])
        elif pick == "last":
            element = found[-1]
        else:
            element = found[0]
        element.click()
        return element

    def edit_texts(self):
        return self.driver.find_elements(AppiumBy.CLASS_NAME, EDIT_TEXT)

    def type_into(self, element, value: str):
        element.click()
        try:
            element.clear()
        except Exception:  # noqa: BLE001 - beberapa field Flutter tidak mendukung clear()
            pass
        element.send_keys(value)

    def hide_keyboard(self):
        try:
            self.driver.hide_keyboard()
        except Exception:  # noqa: BLE001
            pass

    # --------------------------------------------------------------- gestur
    def swipe(self, direction: str = "up", percent: float = 0.6, area: dict | None = None):
        size = self.driver.get_window_size()
        area = area or {"left": 0, "top": int(size["height"] * 0.15), "width": size["width"], "height": int(size["height"] * 0.7)}
        self.driver.execute_script("mobile: swipeGesture", {**area, "direction": direction, "percent": percent})

    def scroll_until(self, text: str, exact: bool = True, max_swipes: int = 8):
        for _ in range(max_swipes + 1):
            if self.has(text, exact):
                return True
            self.swipe("up", 0.6)
        raise AssertionError(f"'{text}' tidak ditemukan setelah {max_swipes} kali scroll")

    def pull_to_refresh(self):
        size = self.driver.get_window_size()
        x = size["width"] // 2
        self.driver.execute_script("mobile: dragGesture", {
            "startX": x, "startY": int(size["height"] * 0.30), "endX": x, "endY": int(size["height"] * 0.80), "speed": 1500,
        })
