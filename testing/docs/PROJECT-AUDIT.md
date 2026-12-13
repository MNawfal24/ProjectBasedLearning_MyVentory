# PROJECT AUDIT — MyVentory

| | |
|---|---|
| Tahap | 1 dari 6 (Project Audit) |
| Tanggal | 6 Desember 2026 |
| Sumber | `ProjectBasedLearning_MyVentory_1.zip` (snapshot folder `ProjectBasedLearning_MyVentory - Copy`), `MyVentory_Test_Plan_v1_0.docx`, `MyVentory_Test_Scenario_Case_v1_0.xlsx` |
| Metode | Pembacaan kode statis. **Tidak ada yang dijalankan** (lingkungan audit tanpa Docker, emulator, maupun akses jaringan). |
| Tidak diperiksa | `.git/`, artefak build (`Mobile/build`, `.dart_tool`), isi file CSV `ML/data` (hanya nama), notebook, folder `secrets/` (di zip hanya direktori kosong) |

Semua temuan di dokumen ini berstatus **terverifikasi statis** (terlihat langsung di kode snapshot ini) kecuali ditandai *perlu verifikasi ulang*.

---

## 1. Arsitektur

| Komponen | Folder | Teknologi | Peran |
|---|---|---|---|
| Backend + Web | `WebFlask/` | Flask 3.1, SQLAlchemy 2, Flask-Login, Flask-WTF (CSRF), Flask-Limiter, passlib bcrypt, gunicorn | Satu blueprint `api_v1` melayani Web dan Mobile; menyajikan SPA |
| Frontend web | `WebFlask/resources/js` | Vue 3, router/loader buatan sendiri (`lib/inertia.js`), Vite 8, Tailwind 4, ECharts, reka-ui | Dashboard admin |
| Mobile | `Mobile/` | Flutter (Dart ≥3.0), Dio, flutter_secure_storage, firebase_messaging | Aplikasi staf (`applicationId` `com.myventory.myventory`) |
| ML API | `API/` | Flask 3.0, pydantic 2, scikit-learn 1.6, statsmodels, joblib | Model `sales_forecast` v1.0.0 |
| ML riset | `ML/` | Jupyter, skrip Python, `ML/data/{Transactions,Stock,ItemMaster}.csv` | Notebook dan dataset seed |
| Infrastruktur | `docker-compose.yml`, `Docker/` | PostgreSQL 16, Docker Compose | `db`, `web` (port 8080→8000), `api` (internal 8000), profil `test` |

Alur: `Web / Mobile → /api/v1 (WebFlask) → PostgreSQL`, dan `WebFlask → ML API (http://api:8000/api/v1, timeout 10 s)`.

Perubahan penting dibanding snapshot lama: **`/web-api/*` dihapus** dan kini menjawab **410** (diuji di `test_web_api_is_gone`). Web sekarang memakai `/api/v1` dengan sesi cookie + CSRF.

## 2. Backend `/api/v1` (WebFlask)

### 2.1 Autentikasi

- **Token Bearer**: `POST /auth/login` (tanpa `client`, atau `client=mobile`) menerbitkan token berformat `id|secret`; database hanya menyimpan SHA-256. `abilities` selalu `["read","write"]`. `expires_at` tidak pernah diisi.
- **Sesi web**: `login` dengan `client=web` (khusus admin) memakai Flask-Login. Request tulis dengan sesi wajib `X-CSRFToken`; request ber-Bearer dikecualikan dari CSRF.
- `client=mobile` + akun admin → **403** “Akun admin hanya dapat masuk melalui dashboard web.”; `client=web` + akun staf → **422**.
- Logout: token dihapus dari database, atau sesi dibersihkan.

### 2.2 Endpoint (dari dekorator di `api_v1.py`)

| Method | Path | Akses |
|---|---|---|
| GET | `/health` | publik |
| POST | `/auth/login` | publik (CSRF jika `client=web`) |
| GET | `/auth/session` | publik (mengembalikan `authUser` dan `csrf_token`) |
| GET, POST | `/auth/me`, `/auth/logout` | login |
| GET | `/outlets`, `/outlets/{id}` | read |
| GET | `/products`, `/products/{id}` | read |
| POST, PATCH, DELETE | `/products`, `/products/{id}` | write + **admin** |
| PATCH | `/products/{id}/supplier` | write (**tanpa admin**) |
| GET | `/stocks`, `/stocks/{id}`, `/stocks/summary`, `/stocks/movements` | read |
| POST | `/stocks/movements` | write (**tanpa admin**) |
| PATCH | `/stocks/{id}` (batas minimum) | write (**tanpa admin**) |
| POST | `/stocks/rebuild` | write + admin |
| GET | `/transactions`, `/transactions/{id}`, `/transactions/meta` | read |
| POST, DELETE | `/transactions`, `/transactions/{id}` | write + admin |
| GET, POST, PATCH, DELETE | `/users`, `/users/{id}`, `/users/{id}/password` | admin |
| POST, DELETE | `/push-devices` | write |
| GET | `/push-devices` | admin |
| GET | `/notifications` | read |
| POST | `/notifications/read` | read |
| POST | `/notifications` | admin |
| GET | `/dashboard/summary` | read |
| GET | `/predictions/sales-forecast` | read (proxy ke ML API) |

### 2.3 Database (11 tabel, `models.py`)

`users`, `outlets`, `products`, `stocks`, `stock_movements`, `transactions`, `transaction_items`, `personal_access_tokens`, `push_devices`, `notifications`, `notification_reads`. Produk memakai soft delete (`deleted_at`).

### 2.4 Service

`StockLedger` (saldo = jumlah `stock_movements`, memicu notifikasi stok), `SalesRecorder` (pajak 11%, memanggil ledger), `DashboardStats`, `ml_client`, `NotificationService`, `fcm`.

## 3. Web UI

- Halaman: `/` (landing), `/login`, `/dashboard`, `/transactions`, `/stock`, `/products`, `/users`, `/notifications` (hanya admin). Halaman selain landing dan login dilindungi di sisi klien dan server.
- `Auth/Register.vue` masih ada di repositori tetapi **tidak ada rute `/register`** (jatuh ke halaman 404).
- **Locator**: tidak ada satu pun `data-testid`/`data-cy`; hanya 12 `aria-label`. Cypress harus memakai teks, role, dan placeholder yang ditemukan di template. Tidak ada locator yang akan dikarang.
- Build: Vite → `static/dist` (tahap `assets` pada `Docker/webflask/Dockerfile`).

## 4. Mobile (Flutter)

- Halaman: Landing, Login, Dashboard (KPI, chip outlet, grafik penjualan + prediksi 7 hari), Products (pencarian, filter All/In Stock/Low Stock/Out of Stock, paginasi 20 item), Product Detail, Profile, Settings, Notifications, Inventory Threshold, Store Management.
- Navigasi bawah: Dashboard, Products, Profile.
- Fitur tulis di UI staf: **Tambah Stok**, **ubah batas minimum**, **ubah info supplier**.
- `Semantics`: hanya satu (“Notifikasi stok”); tidak ada `Key`. Locator Appium bergantung pada label teks pada accessibility tree.
- Base URL: `--dart-define=API_BASE_URL` (bawaan `http://10.0.2.2:8080/api/v1`).
- **Tidak ada folder `Mobile/test` maupun `Mobile/integration_test`** (konsisten dengan R-04 pada Test Plan).

## 5. ML API

Endpoint: `GET /health`, `/ready`, `/models`, `/models/{id}`, `POST /sales-forecast`, `POST /models/{id}/evaluate`, `GET /metrics/`, `/metrics/models`, `/metrics/models/{id}`, `POST /metrics/reset`. Hanya `sales_forecast` yang terdaftar. Horizon 1–14, field tambahan ditolak. Metrik disimpan in-memory. Port tidak dipublikasikan ke host.

## 6. Docker dan data

- `web` menunggu `db` sehat, menjalankan `flask init-db`, lalu `flask seed` hanya bila `MYVENTORY_SEED=true`. Container berjalan sebagai pengguna non-root (uid 10001).
- Profil `test` memakai database `myventory_test` (dibuat oleh `Docker/db/init-test-database.sql` hanya pada volume baru).
- Folder `secrets/` dipasang read-only untuk kredensial FCM.

## 7. Tes dan CI yang sudah ada

| Lokasi | Isi |
|---|---|
| `WebFlask/tests` | 24 fungsi tes di 4 berkas (`test_api_v1`, `test_notifications`, `test_smoke_endpoints`, `conftest`). Memakai **SQLite sementara** dan `RATELIMIT_ENABLED=False` |
| `API/tests` | 36 fungsi tes di 7 berkas (sistem, prediksi, inferensi, evaluasi, metrik, ketersediaan artefak, docker) |
| `Docker/verify/click_through.py` | Skrip Playwright (Python) untuk klik-telusur dashboard |
| `Mobile/test` | tidak ada |
| CI | tidak ada (`.github` hanya berisi hook `java-upgrade` yang tidak relevan) |

Rencana: tes yang sudah ada **tidak diubah**. Suite baru ditempatkan di `testing/` dan dapat memakai ulang fixture mereka bila perlu.

## 8. Ketidaksesuaian dan temuan

### 8.1 Dokumen vs kode (butuh keputusan pemilik proyek)

| ID | Ketidaksesuaian | Bukti | Test case terdampak |
|---|---|---|---|
| **CR-01** | Dokumentasi dan Test Plan (R-01) menyatakan staf **tidak boleh** mencatat stok/ubah batas minimum dan token mobile “hanya izin baca → 403”. Kode: token selalu `["read","write"]`; `POST /stocks/movements`, `PATCH /stocks/{id}`, `PATCH /products/{id}/supplier` tidak memakai `admin_required`; aplikasi mobile menyediakan Tambah Stok/ubah minimum/supplier; tes proyek `test_mobile_writes_with_bearer_skip_csrf` justru menegaskan **201** | `Docs/README.md` tabel peran dan baris “izin baca”; `api_v1.py: login()`; `stocks_store()`; `tests/test_api_v1.py` | TC-WEB-ROLE-003, TC-WEB-ROLE-004, TC-SEC-001 |
| **CR-02** | TC meminta UI menampilkan error forecast **dan tombol Retry**. Aplikasi tidak punya pesan error forecast maupun tombol Retry; hanya pull-to-refresh (`RefreshIndicator`). Kegagalan forecast hanya menyimpan `salesForecastError` tanpa tampilan | `dashboard_page.dart`, `inventory_store.dart: fetchSalesForecast()` | TC-MOB-FORECAST-003 |
| **CR-03** | TC meminta aplikasi **kembali ke login** saat 401. `ApiClient.onAuthStateChanged` dipanggil tetapi **tidak pernah diisi** di mana pun, sehingga `AuthController` tidak diberi tahu | `core/network/api_client.dart` baris 16 dan 53 | TC-MOB-AUTH-005 |
| **CR-04** | Pemulihan sesi hanya terjadi jika pengguna mencentang **“Ingat saya”** (token baru ditulis ke secure storage bila `rememberMe`). Selain itu `me()` menyimpan seluruh respons `{"data": {...}}` sebagai `user`, padahal server membungkus profil di `data`, sehingga nama/email profil setelah pemulihan sesi jatuh ke “Pengguna” dan “-” | `auth_repository.dart: login(), me()`; `api_v1.py: me()` | TC-MOB-AUTH-004 |
| **CR-05** | TC memverifikasi persamaan ledger `OpeningStock + StockIn − StockOut = ClosingStock`. Kolom itu hanya ada di `Stock.csv`; database menyimpan `stock_movements` dan `stocks.quantity` (saldo = jumlah pergerakan) | `ML/data/Stock.csv`, `stock_ledger.py` | TC-WEB-STOCK-003 |

Sikap pengujian: **expected result di workbook tidak diubah.** Tes ditulis sesuai dokumen; bila kode berbeda, tes akan **FAIL** dan dicatat sebagai calon defect, bukan disesuaikan.

### 8.2 Temuan kode (terverifikasi statis di snapshot ini)

| ID | Temuan | Lokasi |
|---|---|---|
| FND-01 | `GET /predictions/sales-forecast?horizon_days=abc` → `int()` gagal → **500** “Server Error” (seharusnya 422) | `api_v1.py: predictions_sales()` |
| FND-02 | Tidak ada pembatasan percobaan login (`Limiter(default_limits=[])`, tanpa dekorator di `api_v1.py`) | `extensions.py` |
| FND-03 | `POST /transactions` menerima produk yang sudah di-soft-delete atau nonaktif (hanya cek baris ada) | `api_v1.py: transactions_store()` |
| FND-04 | Saldo bisa negatif: `StockLedger.record()` dan `type=out` tidak memeriksa saldo | `stock_ledger.py`, `stocks_store()` |
| FND-05 | `seed_admin()` mengembalikan password admin ke nilai konfigurasi **setiap boot dengan seed aktif**; dengan `MYVENTORY_SEED=false` admin **tidak dibuat** sama sekali | `seeders.py`, `entrypoint.sh` |
| FND-06 | Token tanpa masa berlaku; reset password tidak mencabut token lama (hapus akun mencabutnya) | `api_v1.py: login(), users_password(), users_destroy()` |
| FND-07 | Profil `test` pada Compose menyiapkan Postgres `myventory_test`, tetapi `conftest.py` memaksa SQLite sementara sehingga database itu tidak dipakai | `docker-compose.yml`, `tests/conftest.py` |
| FND-08 | Fitur notifikasi/FCM/push device (7 tes internal) **tidak punya Test Case** di workbook (17 TS) | `api_v1.py`, `services/notifications.py` |

*Perlu verifikasi ulang saat eksekusi*: temuan lama pada snapshot sebelumnya yang tidak dibaca ulang di sini (penjualan di atas saldo oleh `SalesRecorder`, definisi “menipis” antara dashboard dan halaman stok, paginasi `page` di luar rentang).

Temuan lama yang **sudah diperbaiki** pada snapshot ini: `occurred_at` tidak valid kini dijawab 422 oleh `stocks_store` dan `transactions_store`.

## 9. Konsistensi dokumen pengujian

- Workbook diverifikasi: **17 Test Scenario dan 71 Test Case** (sesuai Test Plan). ID dipertahankan apa adanya.
- Workbook berisi 2 data validation, 1 conditional formatting, dan freeze panes pada sheet Test Case; pelaporan Excel harus menjaganya.
- Test Plan memuat R-01 sampai R-05; audit ini menambah CR-02 sampai CR-05 dan FND-01 sampai FND-08.

## 10. Implikasi bagi Tahap 2 dan 3

1. Web UI diuji lewat `/api/v1` + sesi; **jangan** memakai `/web-api`.
2. Cypress memakai teks/role yang ada di template Vue; locator dicatat per halaman setelah membaca template.
3. Appium memakai accessibility tree (label teks); tes yang bergantung pada perilaku belum ada (CR-02/03/04) diberi tag dan dilaporkan FAIL jujur.
4. Tes yang mengubah data hanya jalan bila `E2E_ALLOW_DESTRUCTIVE=1` **dan** URL target termasuk daftar host yang diizinkan.
5. Tes Docker (TC-DOCKER-*) memerlukan Docker CLI di komputer Anda dan akan **BLOCKED** bila tidak tersedia.

---

## 11. Pembaruan Tahap 3 (implementasi)

Temuan baru saat membaca template Vue untuk menulis tes UI:

| ID | Temuan | Lokasi | Test case |
|---|---|---|---|
| **CR-06** | UI web tidak menyediakan kontrol **hapus produk** (halaman Produk hanya punya 'Tambah produk' dan 'Ubah'); API `DELETE /products/{id}` ada. UI juga tidak punya pembatalan transaksi | `resources/js/Pages/Products/Index.vue`, `Transactions/Index.vue` | TC-WEB-PROD-005 |
| FND-09 | Form penjualan dan pergerakan stok menetapkan produk/outlet pertama sebagai nilai awal; kirim tanpa mengubah apa pun membuat transaksi/pergerakan sungguhan pada waktu 'sekarang' (menggeser jendela dashboard). Tes UI selalu mengisi tanggal data terakhir | `Pages/Transactions/Index.vue`, `Pages/Stock/Index.vue` | TC-WEB-SALES-003 |
| FND-10 | Halaman Stok menyegarkan data otomatis tiap 15 detik (`useAutoRefresh`); tes UI memakai assertion yang dapat di-retry | `Pages/Stock/Index.vue` | TC-WEB-STOCK-* |

Catatan: `WebFlask/tests` ada (24 fungsi tes) dan tidak diubah. Locator web: tidak ada `data-testid`, tetapi ada `id` stabil (`#email`, `#password`, `#product-search`, `#stock-outlet`, `#move-qty`, `#form-time`, `#product-0`, `#qty-0`, `#user-email`, `#outlet-filter`) dan `aria-label` ("Periode", "Main"). Locator Mobile berasal dari teks yang terverifikasi di kode Dart.
