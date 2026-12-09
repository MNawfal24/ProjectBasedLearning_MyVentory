"""Page Object seluruh layar yang diuji. Setiap teks berasal dari kode Flutter (lihat komentar)."""
from __future__ import annotations

import re

from .base import BUTTON, Screen


class LandingScreen(Screen):
    """Mobile/lib/pages/auth/landing_page.dart: tombol 'Masuk'."""

    def is_displayed(self) -> bool:
        return self.has("Masuk") and len(self.edit_texts()) == 0 and not self.has("Dashboard")

    def wait_loaded(self):
        return self.wait_until(self.is_displayed, message="halaman landing tidak tampil")

    def open_login(self):
        self.tap("Masuk", clazz=BUTTON)
        return LoginScreen(self.driver)


class LoginScreen(Screen):
    """Mobile/lib/pages/auth/login_page.dart: dua field teks, 'Ingat saya', tombol 'Masuk', snackbar kesalahan."""

    def is_displayed(self) -> bool:
        return len(self.edit_texts()) >= 2

    def wait_loaded(self):
        return self.wait_until(self.is_displayed, message="halaman login tidak tampil")

    def set_remember(self, wanted: bool):
        element = self.wait_until(lambda: self.elements("Ingat saya", exact=False), message="opsi 'Ingat saya' tidak ditemukan")[0]
        state = (element.get_attribute("checked") or "false").lower() == "true"
        if state != wanted:
            element.click()

    def sign_in(self, email: str, password: str, remember: bool = False):
        self.wait_loaded()
        fields = self.edit_texts()
        self.type_into(fields[0], email)
        self.type_into(fields[1], password)
        self.hide_keyboard()
        self.set_remember(remember)
        self.tap("Masuk", clazz=BUTTON)


class ShellScreen(Screen):
    """Mobile/lib/widgets/bottom_nav_bar.dart: navigasi bawah Dashboard, Products, Profile."""

    TABS = ("Dashboard", "Products", "Profile")

    def is_displayed(self) -> bool:
        lines = set(self.lines())
        return all(tab in lines for tab in self.TABS) and len(self.edit_texts()) < 2

    def wait_loaded(self, timeout: float = 30):
        return self.wait_until(self.is_displayed, timeout, "AppShell (navigasi bawah) tidak tampil")

    def open_tab(self, name: str):
        self.tap(name, pick="lowest")  # label tab juga muncul sebagai judul halaman; navigasi ada paling bawah


class DashboardScreen(Screen):
    """Mobile/lib/pages/dashboard/dashboard_page.dart. Nilai KPI: 'N pcs', 'Rp N', 'N SKUs', 'N items'."""

    def wait_loaded(self, timeout: float = 45):
        return self.wait_until(lambda: self.has_matching(r"^\d[\d.]* SKUs$"), timeout, "ringkasan dashboard tidak termuat")

    @staticmethod
    def _digits(text: str) -> int:
        return int(re.sub(r"\D", "", text) or 0)

    def kpis(self) -> dict:
        lines = self.lines()
        pick = lambda pattern: next((ln for ln in lines if re.search(pattern, ln)), None)  # noqa: E731
        pcs, sku, items = pick(r"^[\d.]+ pcs$"), pick(r"^[\d.]+ SKUs$"), pick(r"^[\d.]+ items$")
        revenue = pick(r"^Rp\s?[\d.]+$")
        return {
            "items_sold": self._digits(pcs) if pcs else None,
            "revenue": self._digits(revenue) if revenue else None,
            "products": self._digits(sku) if sku else None,
            "low_stock": self._digits(items) if items else None,
        }

    def chip_labels(self) -> list[str]:
        """Label chip outlet: elemen yang bisa diklik sebaris dengan 'All Outlets'."""
        for attempt in range(2):
            snap = self.snap()
            anchors = snap.nodes_with_line(lambda ln: ln == "All Outlets")
            if anchors:
                top, bottom = snap.bounds(anchors[0])[1], snap.bounds(anchors[0])[3]
                labels = []
                for node in snap.root.iter():
                    box = snap.bounds(node)
                    if box and node.get("clickable") == "true" and top - 10 <= (box[1] + box[3]) // 2 <= bottom + 10:
                        labels += snap.lines_of(node)
                return labels
            self.swipe("down", 0.3)
        return []

    def select_outlet(self, label: str):
        self.tap(label, pick="highest")

    def forecast_subtitle(self) -> str | None:
        return self.has_matching(r"^Pendapatan \d+ hari( \+ 7 hari prediksi)? \(IDR\)$")

    def legend_visible(self, name: str) -> bool:
        return self.has(name)


class ProductsScreen(Screen):
    """Mobile/lib/pages/products/products_page.dart + widgets/product_card.dart ('Stock: N unit')."""

    STATUS_LINES = ("In Stock", "Low Stock", "Out of Stock")

    def wait_loaded(self, timeout: float = 45):
        return self.wait_until(lambda: self.has_matching(r"^Stock: ") or self.has("No matching products"), timeout, "daftar produk tidak termuat")

    def search_box(self):
        return self.wait_until(lambda: (self.edit_texts() or [None])[0], message="kolom pencarian tidak ditemukan")

    def search(self, text: str):
        self.type_into(self.search_box(), text)
        self.hide_keyboard()

    def clear_search(self):
        box = self.search_box()
        box.click()
        try:
            box.clear()
        except Exception:  # noqa: BLE001
            self.type_into(box, "")
        self.hide_keyboard()

    def tap_filter(self, label: str):
        self.tap(label, pick="highest")  # chip ada di atas kartu; kartu juga memuat label status yang sama

    def cards(self, known_names: set[str]) -> list[dict]:
        """Kartu produk yang terlihat: dikenali dari baris 'Stock: N unit' + nama produk yang dikenal dari API."""
        snap = self.snap()
        cards = []
        for node in snap.nodes_with_line(lambda ln: re.match(r"^Stock: ", ln)):
            for container in snap.ancestors(node, 5):
                lines = snap.subtree_lines(container)
                names = [ln for ln in lines if ln in known_names]
                if names:
                    stock = next(re.match(r"^Stock: (-?\d+) (.+)$", ln) for ln in lines if re.match(r"^Stock: ", ln))
                    status = next((ln for ln in lines if ln in self.STATUS_LINES), None)
                    cards.append({"name": names[0], "stock": int(stock.group(1)) if stock else None,
                                  "unit": stock.group(2) if stock else None, "status": status})
                    break
        unique = {c["name"]: c for c in cards}
        return list(unique.values())

    def open_product(self, name: str):
        self.tap(name, exact=True, pick="first")


class ProductDetailScreen(Screen):
    """Mobile/lib/features/product/presentation/pages/product_detail_page.dart."""

    def wait_loaded(self):
        return self.wait_until(lambda: self.has("Product Detail"), message="detail produk tidak tampil")

    def read(self, outlet_code: str) -> dict:
        self.scroll_until("Selling Price")
        lines = self.lines()

        def after(label):
            return lines[lines.index(label) + 1] if label in lines and lines.index(label) + 1 < len(lines) else None

        number = lambda text: int(re.sub(r"\D", "", text or "") or 0)  # noqa: E731
        return {
            "stock": number(after(f"Stock · {outlet_code}")),
            "min_stock": number(after("Minimum Stock")),
            "buy_price": number(after("Purchase Price")),
            "sell_price": number(after("Selling Price")),
            "supplier": after("Supplier"),
            "has_supplier_card": "Supplier Information" in lines,
        }


class ProfileScreen(Screen):
    """Mobile/lib/pages/profile/profile_page.dart: '<role> · <email>', tombol 'Log Out', dialog 'Log out of MyVentory?'."""

    def wait_loaded(self):
        return self.wait_until(lambda: self.has("Log Out", exact=False) or self.has_matching(r"·"), message="halaman profil tidak tampil")

    def shows_email(self, email: str) -> bool:
        return self.has(email, exact=False)

    def log_out(self):
        self.scroll_until("Log Out")
        self.tap("Log Out", clazz=BUTTON, pick="last")
        self.wait_for("Log out of MyVentory?")
        self.tap("Log Out", clazz=BUTTON, pick="last")  # tombol konfirmasi pada dialog berada paling akhir di pohon UI
