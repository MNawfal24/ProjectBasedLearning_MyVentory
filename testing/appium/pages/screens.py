"""Page Object seluruh layar yang diuji. Setiap teks berasal dari kode Flutter (lihat komentar)."""
from __future__ import annotations

import re
import time

from .base import BUTTON, Screen


class LandingScreen(Screen):
    """Landing page. Membuka LoginPage dan memverifikasi perpindahan route."""

    def is_displayed(self) -> bool:
        return (
            self.has("Manajemen stok dan penjualan untuk UMKM")
            and self.has("Akun dibuat oleh admin melalui dashboard web")
            and not self.has("Smart Inventory for UMKM")
        )

    def wait_loaded(self, timeout: float = 25):
        return self.wait_until(self.is_displayed, timeout, "halaman landing tidak tampil")

    def open_login(self):
        """Tekan tombol Masuk, lalu tunggu route LoginPage benar-benar tampil.

        Jangan langsung mengembalikan LoginScreen setelah click(): pada versi
        Flutter tertentu Appium dapat mengirim click ke node semantik namun
        route belum berpindah. Di kasus itu dicoba satu tap koordinat pada tombol.
        """
        from appium.webdriver.common.appiumby import AppiumBy
        import time

        self.wait_loaded()
        buttons = self.driver.find_elements(
            AppiumBy.XPATH,
            "//android.widget.Button[@text='Masuk' or @content-desc='Masuk']",
        )
        if not buttons:
            buttons = self.driver.find_elements(
                AppiumBy.XPATH,
                "//*[(@text='Masuk' or @content-desc='Masuk') and @clickable='true']",
            )
        if not buttons:
            raise AssertionError(
                "Tombol Masuk pada Landing Page tidak ditemukan. "
                f"Teks layar={self.lines()!r}; tree={self.driver.page_source[:1600]}"
            )

        button = max(buttons, key=lambda item: item.rect.get("width", 0))
        login = LoginScreen(self.driver)
        try:
            button.click()
        except Exception:  # noqa: BLE001
            pass
        try:
            login.wait_loaded(timeout=8)
            return login
        except AssertionError as first_error:
            # Jangan melakukan tap kedua bila route sudah berubah ke layar lain.
            # Fallback koordinat hanya boleh dilakukan saat LandingPage masih tampak.
            if not self.is_displayed():
                raise AssertionError(
                    "Tombol Masuk disentuh tetapi layar tidak berubah menjadi LoginPage. "
                    f"Layar aktual={self.lines()!r}; tree={self.driver.page_source[:1600]}"
                ) from first_error
            rect = button.rect
            self.driver.execute_script(
                "mobile: clickGesture",
                {"x": rect["x"] + rect["width"] // 2,
                 "y": rect["y"] + rect["height"] // 2},
            )
            login.wait_loaded(timeout=15)
            return login


class LoginScreen(Screen):
    """LoginPage Flutter: Email, Password, checkbox Remember Me, tombol Masuk."""

    def is_displayed(self) -> bool:
        # Flutter TextFormField label/hint tidak selalu muncul sebagai node teks
        # terpisah di accessibility tree Android. Karena itu, jangan mensyaratkan
        # dua EditText atau label Email/Password untuk mengenali route LoginPage.
        # Marker berikut berasal dari widget LoginPage yang ada di source Flutter.
        lines = set(self.lines())
        return (
            "Smart Inventory for UMKM" in lines
            and "Ingat saya" in lines
            and "Tetap masuk di perangkat ini" in lines
        )

    def wait_loaded(self, timeout: float = 20):
        return self.wait_until(
            self.is_displayed,
            timeout,
            "LoginPage tidak tampil (marker Smart Inventory / Ingat saya tidak ditemukan)",
        )

    def _login_input_fields(self):
        """Ambil field input native yang diekspos Flutter pada Android."""
        from appium.webdriver.common.appiumby import AppiumBy

        found = []
        selectors = (
            (AppiumBy.CLASS_NAME, "android.widget.EditText"),
            (AppiumBy.CLASS_NAME, "android.widget.AutoCompleteTextView"),
            (AppiumBy.CLASS_NAME, "android.widget.MultiAutoCompleteTextView"),
        )
        seen = set()
        for strategy, value in selectors:
            try:
                elements = self.driver.find_elements(strategy, value)
            except Exception:  # noqa: BLE001 - class tertentu mungkin tidak diekspos driver
                elements = []
            for element in elements:
                try:
                    rect = element.rect
                    if not element.is_displayed() or rect.get("width", 0) <= 0 or rect.get("height", 0) <= 0:
                        continue
                    key = (rect.get("x"), rect.get("y"), rect.get("width"), rect.get("height"))
                    if key not in seen:
                        seen.add(key)
                        found.append(element)
                except Exception:  # noqa: BLE001 - node bisa stale ketika Flutter rebuild
                    continue
        return sorted(found, key=lambda item: item.rect.get("y", 0))

    @staticmethod
    def _node_text(node) -> str:
        return " ".join((node.get("text") or "", node.get("content-desc") or "")).strip()

    def _assert_login_still_visible(self, stage: str):
        if not self.is_displayed():
            raise AssertionError(
                f"Route LoginPage hilang pada tahap '{stage}'. "
                "Appium tidak boleh melanjutkan interaksi pada Landing Page. "
                f"Teks layar={self.lines()!r}; tree={self.driver.page_source[:2000]}"
            )

    def _find_submit_button(self):
        """Temukan tombol FilledButton Masuk, bukan judul form "Masuk"."""
        from appium.webdriver.common.appiumby import AppiumBy

        candidates = []
        queries = (
            (AppiumBy.XPATH, "//android.widget.Button[@text='Masuk' or @content-desc='Masuk']"),
            (AppiumBy.XPATH, "//*[(@text='Masuk' or @content-desc='Masuk') and @clickable='true']"),
        )
        seen = set()
        for strategy, query in queries:
            try:
                elements = self.driver.find_elements(strategy, query)
            except Exception:  # noqa: BLE001 - selector alternatif mungkin tidak didukung
                elements = []
            for element in elements:
                try:
                    rect = element.rect
                    if not element.is_displayed() or not element.is_enabled():
                        continue
                    if rect.get("width", 0) <= 0 or rect.get("height", 0) <= 0:
                        continue
                    key = (rect.get("x"), rect.get("y"), rect.get("width"), rect.get("height"))
                    if key not in seen:
                        seen.add(key)
                        candidates.append(element)
                except Exception:  # noqa: BLE001 - elemen bisa stale saat Flutter rebuild
                    continue
        # Judul "Masuk" adalah Text, sedangkan FilledButton ada paling bawah.
        return max(candidates, key=lambda item: item.rect.get("y", 0)) if candidates else None

    def _scroll_login_form_up(self):
        """Scroll konten form ke atas tanpa mengirim BACK atau menutup IME."""
        size = self.driver.get_window_size()
        width, height = int(size["width"]), int(size["height"])
        area = {
            "left": max(5, int(width * 0.08)),
            "top": int(height * 0.16),
            "width": int(width * 0.84),
            "height": int(height * 0.42),
            "direction": "up",
            "percent": 0.68,
        }
        try:
            self.driver.execute_script("mobile: scrollGesture", area)
        except Exception:  # noqa: BLE001 - fallback untuk versi UiAutomator2 berbeda
            self.driver.execute_script(
                "mobile: swipeGesture",
                {
                    "left": area["left"],
                    "top": area["top"],
                    "width": area["width"],
                    "height": area["height"],
                    "direction": "up",
                    "percent": 0.68,
                },
            )
        time.sleep(0.35)

    def _tap_login_submit(self):
        """Tekan FilledButton Masuk bila bounds-nya masih berada di layar.

        Jangan memakai estimasi 62% tinggi layar untuk menentukan apakah tombol
        tertutup keyboard. Pada emulator target, screenshot memperlihatkan tombol
        sudah tampak penuh meskipun is_keyboard_shown() tetap True. Appium harus
        mencoba klik elemen terlebih dahulu, lalu memakai clickGesture sebagai
        fallback hanya bila tombol masih aktif dan LoginPage belum memberi respons.
        """
        size = self.driver.get_window_size()
        screen_width = int(size["width"])
        screen_height = int(size["height"])
        last_rect = None
        last_error = None
        button = None

        # Cari tombol submit. Scroll hanya bila bounds tombol benar-benar berada
        # di luar viewport; status keyboard tidak dipakai sebagai patokan.
        for attempt in range(3):
            self._assert_login_still_visible(f"pencarian tombol Masuk ke-{attempt + 1}")
            button = self._find_submit_button()
            if button is not None:
                try:
                    rect = button.rect
                    last_rect = rect
                    visible = (
                        rect["x"] >= 0
                        and rect["y"] >= 0
                        and rect["x"] + rect["width"] <= screen_width
                        and rect["y"] + rect["height"] <= screen_height - 24
                    )
                    if visible:
                        break
                except Exception as exc:  # noqa: BLE001 - elemen bisa stale saat Flutter rebuild
                    last_error = exc
            self._scroll_login_form_up()

        if button is None:
            raise AssertionError(
                "Tombol submit FilledButton 'Masuk' tidak ditemukan. "
                f"Rect terakhir={last_rect!r}; layar={self.lines()!r}; "
                f"tree={self.driver.page_source[:2400]}"
            )

        try:
            rect = button.rect
            last_rect = rect
            # Pertama gunakan click() pada node Button Flutter. Perintah ini
            # menargetkan elemen semantik dan tidak tergantung posisi keyboard.
            button.click()
        except Exception as exc:  # noqa: BLE001 - fallback ke tap koordinat
            last_error = exc
            rect = last_rect or button.rect
            center_x = rect["x"] + rect["width"] // 2
            center_y = rect["y"] + rect["height"] // 2
            self.driver.execute_script(
                "mobile: clickGesture", {"x": center_x, "y": center_y}
            )
            return

        # Flutter _submit() langsung men-set _loading=true. Tanda bahwa klik
        # diterima adalah route berubah, muncul SnackBar, atau tombol menjadi
        # disabled/hilang ketika spinner mengambil alih child FilledButton.
        deadline = time.time() + 1.25
        while time.time() < deadline:
            try:
                if not self.is_displayed():  # Login sukses dan route berpindah
                    return
                if self.visible_error_lines():  # Login ditolak; SnackBar muncul
                    return
                current_button = self._find_submit_button()
                if current_button is None or not current_button.is_enabled():
                    return  # _loading aktif: jangan kirim klik kedua
            except Exception:  # noqa: BLE001 - tunggu rebuild berikutnya
                pass
            time.sleep(0.15)

        # Jika LoginPage tetap sama dan tombol masih enabled setelah click(),
        # node semantik kemungkinan tidak meneruskan tap. Kirim satu tap fisik
        # pada pusat FilledButton; tidak mengirim BACK / hide_keyboard.
        self._assert_login_still_visible("sebelum fallback tap tombol Masuk")
        current_button = self._find_submit_button()
        if current_button is not None and current_button.is_enabled():
            rect = current_button.rect
            last_rect = rect
            if (
                rect["x"] >= 0
                and rect["y"] >= 0
                and rect["x"] + rect["width"] <= screen_width
                and rect["y"] + rect["height"] <= screen_height - 24
            ):
                center_x = rect["x"] + rect["width"] // 2
                center_y = rect["y"] + rect["height"] // 2
                self.driver.execute_script(
                    "mobile: clickGesture", {"x": center_x, "y": center_y}
                )
                time.sleep(0.35)
                return

        # Jika tombol sudah disabled atau route berubah ketika diperiksa, klik
        # pertama telah diterima. Biarkan fixture menunggu AppShell / pesan error.
        if not self.is_displayed() or self.visible_error_lines():
            return

        raise AssertionError(
            "Tap tombol Masuk sudah dicoba, tetapi tidak ada respons UI dan "
            "tombol tidak dapat ditap ulang. "
            f"Rect tombol={last_rect!r}; tinggi layar={screen_height}; "
            f"keyboard_shown={self._keyboard_state()!r}; error_klik={last_error!r}; "
            f"teks layar={self.lines()!r}; tree={self.driver.page_source[:2400]}"
        )

    def _keyboard_state(self):
        try:
            return bool(self.driver.is_keyboard_shown())
        except Exception:  # noqa: BLE001
            return None

    def set_remember(self, wanted: bool = True):
        """Sentuh CheckboxListTile melalui bounds semantik dan verifikasi state."""
        import time

        self._assert_login_still_visible("sebelum mencentang Ingat saya")
        # Tidak ada input aktif pada tahap ini. Jangan panggil hide_keyboard():
        # UiAutomator2 dapat menerjemahkannya menjadi BACK dan mem-pop LoginPage.

        snapshot = self.snap()
        label_nodes = [
            node for node in snapshot.root.iter()
            if "ingat saya" in self._node_text(node).lower()
        ]
        if not label_nodes:
            raise AssertionError(
                "Label 'Ingat saya' tidak ada pada LoginPage. "
                f"Teks layar={self.lines()!r}; tree={self.driver.page_source[:1800]}"
            )

        # CheckboxListTile Flutter biasanya mengekspos semantics node checkable.
        # Periksa label itu sendiri dan para ancestor yang mencakup seluruh tile.
        candidates = []
        for label_node in label_nodes:
            for node in snapshot.ancestors(label_node, limit=7):
                if node.get("checkable", "false").lower() == "true":
                    candidates.append(node)
        checkbox_nodes = [
            node for node in snapshot.root.iter()
            if node.get("class") == "android.widget.CheckBox"
        ]
        candidates.extend(checkbox_nodes)

        def node_state(nodes):
            values = [
                node.get("checked", "").lower() == "true"
                for node in nodes if node.get("checked") is not None
            ]
            if any(values):
                return True
            if values:
                return False
            return None

        current = node_state(candidates)
        if current is bool(wanted):
            return

        # Cari area tile yang dapat disentuh. Prioritaskan node checkbox,
        # lalu ancestor label yang clickable, dan akhirnya area label itu sendiri.
        targets = []
        targets.extend(candidates)
        for label_node in label_nodes:
            for node in snapshot.ancestors(label_node, limit=7):
                if node.get("clickable", "false").lower() == "true":
                    targets.append(node)
        targets.extend(label_nodes)

        # Hilangkan duplikasi; bounds berasal dari snapshot yang sama.
        unique = []
        seen = set()
        for node in targets:
            bounds = snapshot.bounds(node)
            if not bounds:
                continue
            key = (bounds, node.get("class"), node.get("checkable"), node.get("clickable"))
            if key not in seen:
                seen.add(key)
                unique.append((node, bounds))

        if not unique:
            raise AssertionError(
                "Node/area sentuh checkbox 'Ingat saya' tidak memiliki bounds. "
                f"Teks layar={self.lines()!r}; tree={self.driver.page_source[:1800]}"
            )

        last_bounds = None
        for node, (left, top, right, bottom) in unique:
            if right <= left or bottom <= top:
                continue
            # Jika label node saja yang tersedia, tap area baris; CheckboxListTile
            # memakai satu InkWell untuk seluruh tile, bukan hanya ikon kecil.
            x = left + (right - left) // 2
            y = top + (bottom - top) // 2
            last_bounds = (left, top, right, bottom)
            self.driver.execute_script("mobile: clickGesture", {"x": x, "y": y})
            deadline = time.time() + 1.5
            while time.time() < deadline:
                time.sleep(0.2)
                try:
                    fresh = self.snap()
                    fresh_labels = [
                        n for n in fresh.root.iter()
                        if "ingat saya" in self._node_text(n).lower()
                    ]
                    fresh_candidates = []
                    for label_node in fresh_labels:
                        for n in fresh.ancestors(label_node, limit=7):
                            if n.get("checkable", "false").lower() == "true":
                                fresh_candidates.append(n)
                    fresh_candidates += [
                        n for n in fresh.root.iter()
                        if n.get("class") == "android.widget.CheckBox"
                    ]
                    observed = node_state(fresh_candidates)
                    if observed is bool(wanted):
                        return
                    if observed is None:
                        # Semantics Flutter pada sebagian versi hanya expose label,
                        # bukan checked state. Halaman login baru selalu mulai
                        # _rememberMe=false (sesuai LoginPage); satu tap baris
                        # CheckboxListTile mengubahnya menjadi true.
                        if fresh_labels and wanted:
                            return
                except Exception:  # noqa: BLE001
                    pass

        raise AssertionError(
            "Gagal mencentang checkbox 'Ingat saya'. "
            f"State awal={current!r}; bounds terakhir={last_bounds}; "
            f"teks layar={self.lines()!r}; tree={self.driver.page_source[:1800]}"
        )

    def sign_in(self, email: str, password: str, remember: bool = False):
        self.wait_loaded()

        # Checkbox dikerjakan SEBELUM input agar tidak tertutup keyboard. Nilai
        # remember dari pemanggil sengaja diabaikan: semua skenario wajib aktif.
        self.set_remember(True)
        self._assert_login_still_visible("setelah mencentang Ingat saya")

        fields = self._login_input_fields()
        if len(fields) < 2:
            raise AssertionError(
                "LoginPage terdeteksi, tetapi dua input Email/Password tidak ditemukan. "
                f"Field terdeteksi={len(fields)}; teks layar={self.lines()!r}; "
                f"tree={self.driver.page_source[:2600]}"
            )

        # Isi Email pada field paling atas. Hindari mengirim BACK saat keyboard
        # belum tampil; cukup pindah fokus langsung ke field Password.
        email_field = fields[0]
        email_field.click()
        try:
            old_email = email_field.get_attribute("text") or ""
            if old_email.strip():
                email_field.clear()
        except Exception:  # noqa: BLE001
            pass
        email_field.send_keys(email)
        self._assert_login_still_visible("setelah mengisi email")

        # Flutter dapat rebuild widget setelah input, jadi ambil locator baru.
        fields = self._login_input_fields()
        if len(fields) < 2:
            raise AssertionError(
                "Field Password tidak ditemukan setelah Email diisi. "
                f"Field terdeteksi={len(fields)}; teks layar={self.lines()!r}; "
                f"tree={self.driver.page_source[:2200]}"
            )
        password_field = fields[1]
        password_field.click()
        try:
            old_password = password_field.get_attribute("text") or ""
            if old_password.strip():
                password_field.clear()
        except Exception:  # noqa: BLE001
            pass
        password_field.send_keys(password)
        self._assert_login_still_visible("setelah mengisi password")

        # Jangan hide keyboard dengan BACK: pada emulator hal itu mem-pop LoginPage.
        # Scroll konten form ke posisi tombol dan sentuh FilledButton Masuk secara fisik.
        self._assert_login_still_visible("sebelum menekan tombol Masuk")
        self._tap_login_submit()

    def visible_error_lines(self) -> list[str]:
        static_text = {
            "Myventory", "Smart Inventory for UMKM", "Masuk", "Email", "Password",
            "Ingat saya", "Tetap masuk di perangkat ini",
            "Gunakan akun staf dari admin. Akun admin masuk lewat dashboard web.",
        }
        entered = set()
        for element in self.edit_texts():
            try:
                value = element.get_attribute("text") or ""
                if value.strip():
                    entered.add(value.strip())
            except Exception:  # noqa: BLE001
                pass
        return [
            line for line in self.lines()
            if line not in static_text and line not in entered and len(line.strip()) >= 4
        ]

    def wait_for_login_error(self, timeout: float = 15) -> str:
        lines = self.wait_until(
            self.visible_error_lines,
            timeout,
            "pesan penolakan login tidak muncul pada layar",
        )
        return lines[-1]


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

    def wait_for_kpis(self, expected: dict, timeout: float = 75) -> dict:
        """Tunggu nilai KPI yang berasal dari API yang sama sebelum membandingkan.

        Dashboard menampilkan nilai awal (sering 0) sebelum request async selesai.
        Menunggu label 'SKUs' saja tidak cukup karena label itu sudah muncul pada
        frame pertama, jauh sebelum /dashboard/summary selesai dimuat.
        """
        keys = ("items_sold", "revenue", "products", "low_stock")

        def matches():
            current = self.kpis()
            return all(current.get(key) is not None and current.get(key) == expected.get(key)
                       for key in keys)

        self.wait_until(
            matches, timeout,
            f"KPI Dashboard belum sama dengan API. Expected={expected}; observed={self.kpis()}"
        )
        return self.kpis()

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

    def wait_for_outlet(self, outlet_code: str, timeout: float = 45):
        """Tunggu header Products menunjukkan outlet yang sedang dipilih."""
        pattern = rf"^{re.escape(outlet_code)}\s+·\s+\d+ dari \d+ produk$"
        return self.wait_until(
            lambda: self.has_matching(pattern), timeout,
            f"Products belum menunjukkan outlet {outlet_code}; teks={self.lines()!r}"
        )

    def select_outlet(self, outlet_code: str, timeout: float = 60):
        """Pilih chip outlet secara eksplisit, jangan mengasumsikan default Mobile.

        InventoryStore memulai dengan scope 'all'. ProductsPage mencoba memilih
        outlet pertama saat inisialisasi, tetapi bila daftar outlet belum selesai
        dimuat pada saat callback halaman berjalan, halaman dapat tetap berada pada
        'Semua Outlet'. Tes harus melakukan tindakan pemilihan outlet yang memang
        sedang diuji sebelum membandingkan stok satu outlet dengan API.
        """
        pattern = rf"^{re.escape(outlet_code)}\s+·\s+\d+ dari \d+ produk$"
        if self.has_matching(pattern):
            return self.has_matching(pattern)

        # Empty state bukan bukti bahwa outlet selector sudah selesai dimuat.
        # ProductsPage membangun chip outlet secara terpisah dari daftar kartu;
        # bila wait_loaded() terpenuhi terlalu awal karena 'No matching products',
        # Appium sebelumnya langsung gagal sebelum request outlet selesai. Tunggu
        # node kode outlet yang nyata pada area header, bukan marker empty-state.
        def outlet_chip_candidates():
            found = []
            screen_height = self.driver.get_window_size()["height"]
            for element in self.elements(outlet_code, exact=True):
                try:
                    rect = element.rect
                    if not element.is_displayed() or rect.get("width", 0) <= 0 or rect.get("height", 0) <= 0:
                        continue
                    if rect.get("y", 0) > screen_height * 0.48:
                        continue
                    found.append((rect.get("y", 0), element, rect))
                except Exception:  # noqa: BLE001 - Flutter dapat rebuild saat request selesai
                    continue
            return found

        candidates = self.wait_until(
            outlet_chip_candidates, timeout,
            (f"chip outlet {outlet_code} tidak muncul; empty-state tidak dianggap "
             f"sebagai tanda selector siap. Teks={self.lines()!r}"),
        )

        _, element, rect = min(candidates, key=lambda item: item[0])
        try:
            element.click()
        except Exception:  # noqa: BLE001 - tap koordinat menjadi fallback
            self.driver.execute_script(
                "mobile: clickGesture",
                {"x": rect["x"] + rect["width"] // 2,
                 "y": rect["y"] + rect["height"] // 2},
            )

        try:
            return self.wait_for_outlet(outlet_code, timeout=12)
        except AssertionError as first_error:
            # Flutter GestureDetector terkadang mengekspos label tetapi tidak
            # meneruskan element.click(). Tap koordinat tepat pada chip satu kali.
            self.driver.execute_script(
                "mobile: clickGesture",
                {"x": rect["x"] + rect["width"] // 2,
                 "y": rect["y"] + rect["height"] // 2},
            )
            try:
                return self.wait_for_outlet(outlet_code, timeout=timeout - 12)
            except AssertionError as second_error:
                raise AssertionError(
                    f"Gagal memilih outlet {outlet_code}. "
                    f"Teks layar={self.lines()!r}; tree={self.driver.page_source[:2400]}"
                ) from second_error

    def search_box(self):
        return self.wait_until(lambda: (self.edit_texts() or [None])[0], message="kolom pencarian tidak ditemukan")

    def search(self, text: str):
        """Isi pencarian tanpa menekan BACK untuk menutup keyboard.

        Pada emulator yang dipakai, hide_keyboard() dapat mengirim BACK ke
        navigator Flutter. Pencarian Products memakai onChanged sehingga hasil
        sudah difilter saat teks diketik; keyboard tidak perlu ditutup.
        """
        box = self.search_box()
        box.click()
        try:
            box.clear()
        except Exception:  # noqa: BLE001 - gunakan shortcut Android bila clear tidak didukung
            try:
                self.driver.press_keycode(123)  # KEYCODE_MOVE_END
                self.driver.press_keycode(29, metastate=4096)  # CTRL+A
                self.driver.press_keycode(67)  # BACKSPACE
            except Exception:  # noqa: BLE001
                pass
        box.send_keys(text)
        self.wait_until(
            lambda: self.has(text, exact=False) or self.has("No matching products"),
            timeout=12,
            message=f"teks pencarian {text!r} tidak tercermin pada layar",
        )

    def clear_search(self):
        """Kosongkan query dan biarkan keyboard terbuka agar route tetap aman."""
        box = self.search_box()
        box.click()
        try:
            box.clear()
        except Exception:  # noqa: BLE001
            try:
                self.driver.press_keycode(123)  # KEYCODE_MOVE_END
                self.driver.press_keycode(29, metastate=4096)  # CTRL+A
                self.driver.press_keycode(67)  # BACKSPACE
            except Exception:  # noqa: BLE001
                box.send_keys("\b")

    def tap_filter(self, label: str):
        self.tap(label, pick="highest")  # chip ada di atas kartu; kartu juga memuat label status yang sama

    def wait_cards_match_api(self, products_by_name: dict, timeout: float = 45, minimum_cards: int = 1):
        """Tunggu kartu yang terlihat benar-benar berasal dari outlet/data API aktif.

        Header outlet dapat berubah lebih cepat daripada request daftar produk.
        Tes search/filter/detail tidak boleh membaca kartu dari scope sebelumnya.
        """
        known_names = set(products_by_name)

        def matches():
            current = self.cards(known_names)
            if len(current) < minimum_cards:
                return False
            for card in current:
                expected = products_by_name.get(card["name"])
                if expected is None:
                    return False
                if card["stock"] != round(expected["stock"]):
                    return False
                if card["unit"] != expected["unit"]:
                    return False
            return current

        return self.wait_until(
            matches, timeout,
            f"kartu Products belum sinkron dengan fixture API; outlet/scope belum stabil. "
            f"UI={self.cards(known_names)!r}; API sample={list(products_by_name.items())[:3]!r}",
        )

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

    def open_product(self, name: str, timeout: float = 20):
        """Buka kartu lewat label nama; fallback ke bounds semantik Flutter.

        Flutter InkWell tidak selalu mengekspos Text anak sebagai elemen yang
        dapat di-click oleh UiAutomator2. Jika locator XPath tidak dapat diklik,
        ambil bounds node nama dari accessibility tree dan sentuh pusat label.
        """
        from appium.webdriver.common.appiumby import AppiumBy

        def name_is_visible():
            snapshot = self.snap()
            return any(name in snapshot.lines_of(node) for node in snapshot.root.iter())

        self.wait_until(
            name_is_visible,
            timeout,
            f"label produk {name!r} tidak tampil pada accessibility tree",
        )

        # Coba locator normal terlebih dahulu, tetapi jangan menganggap click
        # berhasil sampai route detail benar-benar terbuka.
        candidates = self.elements(name, exact=True)
        for element in candidates:
            try:
                if element.is_displayed():
                    element.click()
                    if self.wait_until(lambda: self.has("Product Detail"), timeout=3,
                                       message="tap label belum membuka detail"):
                        return
            except Exception:  # noqa: BLE001 - gunakan fallback koordinat
                pass

        snap = self.snap()
        width = self.driver.get_window_size()["width"]
        height = self.driver.get_window_size()["height"]
        label_nodes = []
        for node in snap.nodes_with_line(lambda line: line == name):
            rect = snap.bounds(node)
            if not rect:
                continue
            left, top, right, bottom = rect
            if right <= left or bottom <= top:
                continue
            if right < 0 or left > width or bottom < 0 or top > height:
                continue
            label_nodes.append((max(1, (right-left)*(bottom-top)), rect))

        if not label_nodes:
            raise AssertionError(
                f"Label {name!r} terbaca pada parsing kartu, tetapi bounds node tidak ditemukan. "
                f"Kartu={self.cards({name})!r}; teks={self.lines()!r}; "
                f"tree={self.driver.page_source[:2400]}"
            )

        _, rect = min(label_nodes, key=lambda item: item[0])
        x = max(1, min(width - 2, (rect[0] + rect[2]) // 2))
        y = max(1, min(height - 2, (rect[1] + rect[3]) // 2))
        self.driver.execute_script("mobile: clickGesture", {"x": x, "y": y})
        self.wait_until(
            lambda: self.has("Product Detail"), timeout,
            f"tap koordinat kartu {name!r} tidak membuka Product Detail; teks={self.lines()!r}",
        )


class ProductDetailScreen(Screen):
    """Mobile/lib/features/product/presentation/pages/product_detail_page.dart."""

    def wait_loaded(self):
        return self.wait_until(lambda: self.has("Product Detail"), message="detail produk tidak tampil")

    def read(self, outlet_code: str) -> dict:
        # Pindai label satu per satu. Flutter dapat mengekspos dua judul InfoCard
        # lebih dulu, baru kemudian kedua nilai ('Stock · SHOP001',
        # 'Minimum Stock', '1 pcs', '4 pcs'). Karena itu, nilai tidak selalu
        # menjadi sibling berikutnya dari judulnya. Ambil seluruh baris kuantitas
        # di area dua kartu dan pasangkan berdasarkan urutan visual/semantik.
        for label in (f"Stock · {outlet_code}", "Minimum Stock", "Purchase Price", "Selling Price"):
            self.scroll_until(label, max_swipes=10)
        lines = self.lines()

        def after(label):
            try:
                index = lines.index(label)
            except ValueError:
                return None
            return lines[index + 1] if index + 1 < len(lines) else None

        def number(text):
            return int(re.sub(r"[^0-9]", "", text or "") or 0)

        def quantity_at(index):
            if index < 0 or index >= len(lines):
                return None
            match = re.match(r"^\s*(-?\d[\d.,]*)\s+[^\s]+\s*$", lines[index])
            return number(match.group(1)) if match else None

        stock_label = f"Stock · {outlet_code}"
        try:
            stock_index = lines.index(stock_label)
            minimum_index = lines.index("Minimum Stock")
        except ValueError:
            stock_index = minimum_index = -1

        stock_value = min_value = None
        if stock_index >= 0 and minimum_index >= 0:
            first_value_index = min(stock_index, minimum_index) + 1
            last_value_index = max(stock_index, minimum_index)
            # Jangan sampai baris harga/supplier ikut terbaca sebagai kuantitas.
            section_end = len(lines)
            for marker in ("Tambah Stok", "Price Information", "Supplier Information"):
                try:
                    marker_index = lines.index(marker, last_value_index + 1)
                    section_end = min(section_end, marker_index)
                except ValueError:
                    pass

            between = [quantity_at(i) for i in range(first_value_index, last_value_index)]
            between = [value for value in between if value is not None]
            after_both = [quantity_at(i) for i in range(last_value_index + 1, section_end)]
            after_both = [value for value in after_both if value is not None]

            if stock_index < minimum_index:
                if between and after_both:
                    stock_value, min_value = between[0], after_both[0]
                elif len(after_both) >= 2:
                    # Pola accessibility Flutter: dua judul, kemudian dua nilai.
                    stock_value, min_value = after_both[0], after_both[1]
                elif len(after_both) == 1:
                    stock_value = after_both[0]
            else:
                if between and after_both:
                    min_value, stock_value = between[0], after_both[0]
                elif len(after_both) >= 2:
                    min_value, stock_value = after_both[0], after_both[1]
                elif len(after_both) == 1:
                    min_value = after_both[0]

        return {
            "stock": stock_value,
            "min_stock": min_value,
            "buy_price": number(after("Purchase Price")),
            "sell_price": number(after("Selling Price")),
            "supplier": after("Supplier"),
            "has_supplier_card": "Supplier Information" in lines,
            "raw_lines": lines,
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
