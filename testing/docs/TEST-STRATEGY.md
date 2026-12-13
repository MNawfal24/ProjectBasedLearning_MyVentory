# TEST STRATEGY — MyVentory

| | |
|---|---|
| Tahap | 2 dari 6 (Test Design) |
| Tanggal | 6 Desember 2026 |
| Dasar | `PROJECT-AUDIT.md`, Test Plan v1.0, workbook Test Scenario/Case v1.0 |
| Status | Rencana. Belum ada tes yang diimplementasikan atau dijalankan. Seluruh status eksekusi = **NOT RUN**. |

---

## 1. Prinsip

1. **ID sumber tetap.** 17 Test Scenario (`TS-01…TS-17`) dan 71 Test Case (`TC-…`) dipakai apa adanya. Tidak ada ID baru yang menggandakan ID sumber.
2. **Expected result tidak diubah.** Jika kode berbeda dari dokumen, tes tetap ditulis sesuai dokumen dan hasilnya **FAIL** (calon defect). Perbedaan dicatat sebagai `CR-xx` pada `PROJECT-AUDIT.md`.
3. **Hasil jujur.** Status awal semua tes `NOT RUN`. PASS/FAIL hanya berasal dari eksekusi nyata. Tes yang tidak bisa jalan karena lingkungan berstatus `BLOCKED`, bukan `PASS`.
4. **Tidak ada locator, endpoint, atau status code karangan.** Semuanya diambil dari kode (lihat bagian 2 dan 3 audit).
5. **Aman.** Tes yang mengubah data hanya berjalan pada stack QA terisolasi (bagian 5).

## 2. Kategori, alat, dan lokasi

| Kategori | Alat | Folder | Catatan |
|---|---|---|---|
| Unit (backend) | pytest | `testing/unit/backend/` | Memakai SQLite sementara seperti `WebFlask/tests`; tidak mengubah tes yang ada |
| Unit/widget (mobile) | `flutter test` | `Mobile/test/` (runner di `testing/unit/mobile/`) | Pakai fake `AuthController`/`InventoryStore` (konstruktor `MyventoryApp` sudah menerimanya) |
| Web UI | Cypress | `testing/web-ui/cypress/` | **Bukan unit test.** Locator dari teks/role/aria-label di template Vue |
| Mobile UI | Appium + UiAutomator2 | `testing/appium/` | Page Object Model; label dari accessibility tree. **Bukan unit test** |
| Integrasi | pytest (+ requests, Docker CLI) | `testing/integration/{backend-database,backend-ml,web-backend,mobile-backend}` | Satu tes melintasi minimal dua komponen nyata |
| API | pytest + requests (+ koleksi Postman/Newman) | `testing/api/{backend-api,ml-api,collections}` | Satu endpoint per tes: status, skema, validasi, auth, batas |
| E2E | Playwright (Node, `@playwright/test`) | `testing/e2e/` | Memeriksa hasil akhir (data di database/API), bukan sekadar halaman terbuka |
| Flutter integration | `integration_test` | `Mobile/integration_test/` | Tetap di folder Mobile sesuai ketentuan |

Pembedaan yang dijaga: **unit** menguji satu fungsi/kelas tanpa jaringan; **API** menguji satu endpoint; **integrasi** menguji kerja sama komponen; **UI/E2E** menguji dari sisi pengguna.

## 3. Cakupan dan pemetaan otomasi

Pemetaan lengkap per Test Case ada di `COVERAGE-MATRIX.xlsx` (sheet *Coverage Matrix*, ringkasan di sheet *Summary*).

| Kategori utama (per TC) | Jumlah TC |
|---|---|
| Web UI | 20 |
| API | 23 |
| Mobile UI | 15 |
| Integration | 11 |
| Unit | 1 |
| E2E | 1 |
| **Total** | **71** |

| Status otomasi (rencana) | Jumlah TC |
|---|---|
| PLANNED | 63 |
| PLANNED-PARTIAL (butuh Docker CLI atau kendali layanan) | 8 |
| MANUAL-ONLY | 0 (belum ada yang ditetapkan; akan dicatat dengan alasan bila muncul) |

Klarifikasi terbuka yang memengaruhi hasil: **7 TC** (CR-01 s.d. CR-05).

### 3.1 Tes tambahan di luar 71 TC

Workbook sebagian besar berupa black-box UI/API, sehingga kategori Unit, Integrasi, dan E2E hanya punya sedikit TC. Agar kategori itu bermakna, ditambahkan **tes suplemen** dengan ID `AUTO-<JENIS>-<nomor>` (contoh `AUTO-UNIT-001`). Tes suplemen:

- tidak menggantikan atau menggandakan TC sumber;
- mencatat kolom `Requirement` (fungsi atau endpoint di kode) dan, bila relevan, TC terkait;
- dilaporkan terpisah dari TC sumber pada laporan akhir.

Area yang direncanakan: `StockLedger` (saldo, tanda pergerakan, notifikasi lintas batas), `SalesRecorder` (pajak 11%, pembulatan, rollback), `DashboardStats` (KPI, perubahan %, periode), validasi payload produk/stok/transaksi/akun, token (hash, format, kedaluwarsa), notifikasi dan push device (fitur tanpa TC, FND-08), proxy forecast dan pemetaan error ML, konsistensi Web–Mobile–Database, serta alur E2E admin (login → produk → stok → penjualan → dashboard → forecast → logout).

## 4. Pemetaan ke scenario

| Scenario | Area | Alat utama |
|---|---|---|
| TS-01, TS-02 | Autentikasi dan akun Web | Cypress + API |
| TS-03 | Dashboard | Cypress + API; TC-WEB-DASH-004 via Playwright |
| TS-04 | Produk | Cypress + API |
| TS-05 | Stok dan ledger | Cypress + API + pytest (unit/integrasi) |
| TS-06 | Transaksi | Cypress + API + pytest (integrasi) |
| TS-07, TS-08, TS-09 | Mobile | Appium |
| TS-10 sampai TS-13 | ML API | pytest |
| TS-14, TS-15 | Integrasi lintas komponen | pytest (+ Appium untuk sisi mobile) |
| TS-16 | Docker | pytest + Docker CLI |
| TS-17 | Keamanan akses | pytest (API dan konfigurasi) |

## 5. Strategi data uji

### 5.1 Isolasi

- Stack QA terpisah: `docker compose -p myventory_qa` dengan port, volume, dan database sendiri (`myventory_qa`). **Tidak pernah** menyentuh database pengembangan atau produksi.
- Tes unit backend memakai SQLite sementara.
- **Pengaman:** tes yang menulis data berhenti dengan pesan jelas kecuali `E2E_ALLOW_DESTRUCTIVE=1` **dan** host `BACKEND_URL` ada pada `E2E_ALLOWED_HOSTS` (bawaan: `localhost`, `127.0.0.1`).

### 5.2 Kredensial

Semua melalui environment variable: `E2E_ADMIN_EMAIL`, `E2E_ADMIN_PASSWORD`, `E2E_STAFF_EMAIL`, `E2E_STAFF_PASSWORD`, `BACKEND_URL`, `WEB_URL`, `ML_API_URL`, `DB_TEST_URL`, `APPIUM_SERVER_URL`, `ANDROID_UDID`. Tersedia `.env.example` dan `.env.e2e.example`; `.env*` masuk `.gitignore`. Password dan token **disamarkan** pada log dan laporan.

### 5.3 Data dan pembersihan

| Data | Pembuatan | Pembersihan | Catatan |
|---|---|---|---|
| Akun staf uji | `POST /users` oleh admin, email `qa-<run>@…` | `DELETE /users/{id}` (juga mencabut token) | Akun staf tetap dibuat per proses uji, bukan dipakai bersama |
| Produk uji | `POST /products`, nama berawalan `QA-<run>` | `DELETE` (soft delete; baris tetap ada) | Karena soft delete, isolasi database wajib; reset dengan `down -v` |
| Transaksi manual | `POST /transactions` dengan `occurred_at` di dalam rentang data seed | `DELETE /transactions/{id}` (stok dikembalikan) | Tanggal di luar rentang akan menggeser jendela dashboard (periode berakhir pada transaksi terakhir) |
| Pergerakan stok | `POST /stocks/movements` | Pergerakan penyeimbang (tipe berlawanan); ledger bersifat tambah-saja | Saldo akhir kembali, jejak pergerakan tetap ada |
| Data seed (53.820 struk, 94 produk, 3 outlet) | Boot pertama | Tidak diubah | Hanya dibaca |

Tes tidak saling bergantung: setiap tes membuat dan membersihkan datanya sendiri (fixture dengan *finalizer*), dan dapat diulang.

## 6. Pelaporan terpadu

**Skema hasil (satu baris per eksekusi tes):** `test_case_id`, `test_scenario_id`, `test_type`, `test_name`, `preconditions`, `expected_result`, `actual_result`, `execution_status`, `execution_date`, `duration_s`, `environment`, `defect_id`, `evidence_path`.

**Status:** `PASS`, `FAIL`, `BLOCKED`, `SKIPPED`, `NOT RUN`.

| Sumber hasil | Cara menandai TC | Pengumpul |
|---|---|---|
| pytest | `@pytest.mark.tc("TC-…")` atau `@pytest.mark.supp("AUTO-…")` | plugin `conftest` + JUnit XML |
| Cypress | judul `it('[TC-…] …')` | reporter JUnit/mochawesome |
| Playwright | judul `test('[TC-…] …')` | reporter JSON + JUnit |
| Appium | marker pytest yang sama | plugin pytest |
| Flutter | nama tes `[AUTO-…]` | `flutter test --machine` |

**Aturan status:** lulus → PASS; gagal assertion → FAIL; dilewati karena lingkungan tidak tersedia (Docker, emulator, ML) → BLOCKED (alasan wajib); dilewati sengaja → SKIPPED; TC tanpa hasil pada proses itu → NOT RUN. Satu TC yang diuji beberapa alat digabung: ada FAIL → FAIL; ada BLOCKED tanpa FAIL → BLOCKED; semua PASS → PASS.

**Keluaran** (folder `testing/reports/`): `report.html` (dashboard), `results.json`, `junit.xml`, `results.xlsx` (salinan workbook asli dengan kolom Execution Status/Actual Result/Tester/Date/Defect ID terisi, validasi data dan conditional formatting dijaga), serta `evidence/` (screenshot, video, page source, log).

**Dashboard:** total TC; PASS/FAIL/BLOCKED/SKIPPED/NOT RUN; pass rate; ringkasan defect; hasil per jenis pengujian dan per scenario; daftar CR yang terbuka.

## 7. Register risiko

| ID | Risiko | Dampak | Mitigasi |
|---|---|---|---|
| RK-01 | Dokumen dan kode berbeda (CR-01…CR-05) | Banyak TC FAIL karena dokumen, bukan bug | Tandai tiap TC dengan CR; laporkan terpisah; minta keputusan |
| RK-02 | Tes tulis mengotori data | Data seed rusak | Stack QA terpisah, pengaman host, fixture cleanup |
| RK-03 | Produk soft delete tidak benar-benar terhapus | Data uji menumpuk | Awalan `QA-`, reset volume QA |
| RK-04 | Locator UI rapuh (tanpa `data-testid`/`Key`) | Tes UI mudah putus | Locator berbasis teks/role yang terverifikasi di kode; rekomendasi menambah test id |
| RK-05 | Flutter hanya membuka accessibility tree bila layanan aksesibilitas aktif | Appium bisa tidak melihat widget | Verifikasi di perangkat; fallback opsional menyalakan semantics pada build uji |
| RK-06 | Tes ML/Docker butuh layanan yang belum jalan | Status salah | Status BLOCKED dengan alasan, tidak PASS |
| RK-07 | Forecast bergantung artefak model | Tes prediksi tidak stabil | Cek `/ready` sebagai prasyarat |
| RK-08 | Dashboard berakhir pada transaksi terakhir, bukan “hari ini” | Ekspektasi tanggal salah | Hitung ekspektasi dari data, bukan tanggal sistem |
| RK-09 | Emulator/perangkat lambat | Flaky | Wait eksplisit, retry terbatas, tidak ada `sleep` buta |
| RK-10 | Tes mengubah stok memicu notifikasi/FCM | Efek samping | `FCM_ENABLED=false` pada stack QA |

## 8. Urutan implementasi (Tahap 3)

| Paket | Isi | Validasi statis |
|---|---|---|
| ZIP-1 | Fondasi (`.env`, `.gitignore`, `requirements.txt`, pengumpul laporan, penggabung laporan), **API tests** (backend + ML), **unit backend** | `py_compile`, `pytest --collect-only`, uji penggabung laporan dengan data tiruan |
| ZIP-2 | **Integrasi**, **E2E Playwright**, tes Docker/deployment | idem + `tsc`/lint konfigurasi |
| ZIP-3 | **Cypress** Web UI (setelah membaca template Vue untuk locator) | validasi konfigurasi |
| ZIP-4 | **Appium** (Page Object) dan **Flutter** unit/widget/`integration_test` | `py_compile`, `flutter analyze` bila tersedia |

Setiap paket menyertakan README, daftar TC yang tercakup, dan pembaruan kolom *Automation Status* pada Coverage Matrix. Status IMPLEMENTED hanya berarti skrip ada dan lolos pemeriksaan statis, **bukan** bahwa tes sudah lulus.

## 9. Prasyarat di komputer Anda

Python 3.12, Node.js 22, Docker + Docker Compose, Android SDK dengan emulator (atau perangkat), Java 17, Appium 2 dengan driver `uiautomator2`, Flutter 3 (Dart 3).

## 10. Keputusan yang dibutuhkan dari pemilik proyek

Tidak ada yang menghalangi implementasi. Selama belum diputuskan, perilaku bawaan adalah **tes mengikuti dokumen dan dilaporkan FAIL bila kode berbeda**.

1. **CR-01** — Apakah staf boleh menambah stok, mengubah batas minimum, dan mengubah supplier?
2. **CR-02** — Apakah UI forecast perlu pesan error dan tombol Retry?
3. **CR-03** — Apakah 401 harus mengembalikan pengguna ke login (callback belum terhubung)?
4. **CR-04** — Apakah pemulihan sesi tanpa “Ingat saya” diharapkan, dan data profil setelah pemulihan wajib benar?
5. **CR-05** — Setujukah persamaan ledger diuji pada `Stock.csv` dan invarian saldo di database?


---

## 11. Pembaruan Tahap 3 (hasil implementasi)

| Hal | Rencana Tahap 2 | Realisasi |
|---|---|---|
| Status otomasi 71 TC | 63 PLANNED + 8 PLANNED-PARTIAL | 71 IMPLEMENTED (8 butuh Docker/ML aktif); dihitung dari pemindaian kode (`tools/build_matrix.py`) |
| Folder tambahan | — | `common/`, `reporting/`, `tools/`, `scripts/`, `docs/` di dalam `testing/` |
| Pelaporan Cypress | JUnit/mochawesome | JUnit bawaan Cypress + `cypress-blocked.json` untuk status BLOCKED |
| Pelaporan Flutter | `flutter test --machine` | `flutter test --reporter json` (adapter di `reporting/merge_reports.py`) |
| Database uji | `myventory_qa` | Sama; `DB_TEST_URL` wajib memuat `qa`/`test` pada nama database |
| Klarifikasi | CR-01…CR-05 | + CR-06 (tidak ada kontrol hapus produk di UI) |
| Tes tambahan | `AUTO-*` | 101 ID: Unit 44, API 39, Integrasi 10, Web UI 5, Mobile UI 1, E2E 2 |

Kriteria keluar, risiko, dan keputusan pemilik proyek pada bagian 1.5, 7, dan 10 tetap berlaku. Perilaku bawaan: tes mengikuti dokumen dan FAIL bila kode berbeda.
