# Automated Software Testing MyVentory

Salin folder `testing/` ini ke **root proyek MyVentory** (sejajar dengan `API/`, `WebFlask/`, `Mobile/`, `ML/`, `docker-compose.yml`).
Tidak ada kode aplikasi yang diubah. Dokumen acuan: `docs/PROJECT-AUDIT.md`, `docs/TEST-STRATEGY.md`, `docs/COVERAGE-MATRIX.xlsx`.

> **Status jujur.** Seluruh tes di sini baru lolos **pemeriksaan statis**. Aplikasi tidak dijalankan saat penyusunan, jadi hampir semua tes
> berstatus **NOT RUN** sampai Anda menjalankannya (lihat bagian 8). Tidak ada hasil PASS/FAIL yang diisi dari luar eksekusi nyata.

## 1. Jenis pengujian dan alatnya

| Jenis | Alat | Folder | Catatan |
|---|---|---|---|
| Unit (backend) | pytest | `unit/backend/` | Aplikasi WebFlask di SQLite memori, tanpa jaringan |
| Unit/widget (mobile) | `flutter test` | `unit/mobile/flutter/` → dipasang ke `Mobile/test`, `Mobile/integration_test` | Lihat `unit/mobile/flutter/README.md` |
| **API** | pytest + requests, Postman/Newman | `api/backend-api/`, `api/ml-api/`, `api/collections/` | Satu endpoint per tes |
| **Integrasi** | pytest (+ psycopg2, Docker CLI) | `integration/{backend-database,backend-ml,web-backend,mobile-backend,deployment}` | Melintasi ≥ 2 komponen nyata |
| **Web UI** | Cypress | `web-ui/cypress/` | Functional automation, **bukan** unit test |
| **Mobile UI** | Appium + UiAutomator2 | `appium/` | Page Object Model, **bukan** unit test |
| **E2E** | Playwright (+ APIRequestContext) | `e2e/` | Hasil akhir diperiksa di UI dan API |

Pelaporan terpadu: `reporting/` (plugin pytest + penggabung). Pengaman dan konfigurasi: `common/`. Alat bantu: `tools/`, `scripts/`.

## 2. Prasyarat

**Python 3.12** (sama dengan image Docker project; versi 3.13+ sering belum punya wheel untuk paket lama), Node.js 22, Docker + Docker Compose, Java 17 + Android SDK/emulator + Appium 2 (hanya untuk Mobile UI), Flutter 3 (hanya untuk tes Flutter).

## 3. Persiapan

```powershell
# dari root proyek MyVentory
cd testing
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1          # PowerShell.  Jika memakai CMD biasa: .venv\Scripts\activate.bat
pip install -r requirements.txt
pip install -r unit/backend/requirements.txt          # dependensi WebFlask untuk tes unit backend
pip install -r appium/requirements.txt                # hanya bila menjalankan Appium

copy .env.example .env                                # isi E2E_ADMIN_EMAIL / E2E_ADMIN_PASSWORD (milik Anda sendiri)
copy .env.e2e.example .env.e2e                        # idem, untuk Cypress dan Playwright
cd web-ui/cypress ; npm install ; cd ../..
cd e2e ; npm install ; npx playwright install chromium ; cd ..
```
Linux/macOS: ganti perintah aktivasi dan `copy` dengan `source .venv/bin/activate` dan `cp`.

Kredensial hanya dari environment; tidak ada password di source code. `E2E_STAFF_*` boleh kosong (akun staf sementara dibuat lewat admin dan dihapus).

## 4. Stack QA terisolasi (wajib untuk tes yang menulis data)

Salin `.env.example` menjadi `.env`, lalu sesuaikan kredensial admin QA. Default QA memakai port terpisah
agar tidak bentrok dengan stack pengembangan:

- Web/backend: `18080`
- ML API QA: `18000` (hanya dipublikasikan oleh override QA)
- ML API tanpa artefak: `18001`
- PostgreSQL QA: `15432`
- Database aplikasi sekaligus database integrasi QA: `myventory_qa`

### Menjalankan dari CMD (direkomendasikan)

Dari root proyek MyVentory:

```cmd
docker compose -p myventory_qa --env-file testing/.env -f docker-compose.yml -f testing/docker-compose.qa.yml --profile noartifact up -d --build
```

Perintah ini hanya membuat/menjalankan stack QA. Ia tidak menghapus volume. Tunggu sampai layanan sehat:

```cmd
docker compose -p myventory_qa --env-file testing/.env -f docker-compose.yml -f testing/docker-compose.qa.yml ps
curl http://localhost:18080/api/v1/health
curl http://localhost:18000/api/v1/health
curl http://localhost:18001/api/v1/health
```

### Jika volume QA sudah pernah dibuat sebelum revisi ini

Image PostgreSQL hanya menjalankan skrip init ketika volume masih kosong. Karena itu, jika database
`myventory_qa` belum ada pada volume lama, buat satu kali tanpa menghapus volume:

```cmd
docker compose -p myventory_qa --env-file testing/.env -f docker-compose.yml -f testing/docker-compose.qa.yml exec -T db psql -U myventory -d postgres -c "CREATE DATABASE myventory_qa OWNER myventory;"
```

Jika PostgreSQL menjawab bahwa database sudah ada, tidak perlu membuatnya lagi. Setelah itu, recreate
container web agar memakai `DB_DATABASE=myventory_qa` dari `.env`:

```cmd
docker compose -p myventory_qa --env-file testing/.env -f docker-compose.yml -f testing/docker-compose.qa.yml up -d --force-recreate web
```

`DB_TEST_URL` pada `.env` harus menunjuk ke database `myventory_qa` di port `15432`, dengan user/password
yang sama seperti `DB_USERNAME` dan `DB_PASSWORD`. Database tersebut dibuat oleh skrip QA dan skemanya
dibootstrap oleh aplikasi saat web pertama kali terhubung.

### Menghentikan stack dengan aman

Untuk menghentikan container tetapi mempertahankan data QA:

```cmd
docker compose -p myventory_qa --env-file testing/.env -f docker-compose.yml -f testing/docker-compose.qa.yml down --remove-orphans
```

**Jangan gunakan `down -v`, `qa-down`, `docker volume prune`, atau `docker system prune --volumes`**
untuk perbaikan rutin. Perintah tersebut dapat menghapus data QA. Reset volume hanya jika memang
ingin menghapus seluruh data uji dan sudah menyetujui konsekuensinya.

Tes destruktif tetap dijaga oleh `E2E_ALLOW_DESTRUCTIVE=1` dan `E2E_ALLOWED_HOSTS=localhost,127.0.0.1`.
Jangan arahkan suite ini ke database produksi.

## 5. Menjalankan

| Perintah (dari `testing/`) | Isi |
|---|---|
| `pytest unit` | Unit backend + data `Stock.csv` + alat pelaporan |
| `pytest api` / `pytest api/backend-api` / `pytest api/ml-api` | API |
| `pytest integration` / `pytest integration/backend-database` | Integrasi (butuh `DB_TEST_URL`, Docker untuk deployment/ML-down) |
| `cd web-ui/cypress && npx cypress run` | Web UI |
| `cd e2e && npx playwright test` | E2E |
| `pytest appium` | Mobile UI (butuh emulator, APK, server `appium`) |
| `cd ../Mobile && flutter test` | Unit/widget Flutter (setelah `unit/mobile/install_flutter_tests.*`) |
| `python -m reporting.merge_reports` | Gabungkan seluruh hasil menjadi satu laporan |

Pintasan: `scripts/run.ps1 -Suite <api|unit|integration|cypress|appium|e2e|report|all>` atau `scripts/run.sh <suite>`.
Filter penanda: `pytest -m "not destructive"`, `pytest -k TC-WEB-STOCK`, `pytest -m needs_docker`.

**Mobile UI:** bangun APK yang menunjuk ke backend QA, lalu jalankan Appium:
```powershell
cd Mobile ; flutter build apk --debug --dart-define=API_BASE_URL=http://10.0.2.2:18080/api/v1 ; cd ..
appium                                  # terminal terpisah; driver: appium driver install uiautomator2
```

## 6. Membaca laporan

`reports/` (setelah `merge_reports`): `report.html` (dashboard), `results.json`, `junit.xml`, `results.xlsx`, dan —bila `TC_WORKBOOK` diisi—
salinan workbook Excel asli yang terisi (`..._hasil.xlsx`; validasi data dan conditional formatting dipertahankan). Bukti kegagalan ada di `reports/evidence/`.

| Status | Arti |
|---|---|
| PASS | Semua tes yang memetakan TC itu lulus |
| FAIL | Ada tes yang gagal (calon defect atau perbedaan dokumen vs kode, lihat kolom CR) |
| BLOCKED | Tidak bisa dijalankan karena lingkungan (layanan mati, kredensial kosong, Docker/emulator tidak ada) |
| SKIPPED | Dilewati dengan sengaja |
| NOT RUN | Belum ada hasil pada proses itu |

Satu TC dapat diuji beberapa alat: ada FAIL → FAIL; ada BLOCKED tanpa FAIL → BLOCKED; semua PASS → PASS. Hasil aktual disamarkan dari token/password.

## 7. Ketertelusuran

`docs/COVERAGE-MATRIX.xlsx` memetakan 71 Test Case (ID asli dari workbook) ke tes yang **benar-benar ada**: `python tools/build_matrix.py` membangunnya ulang dari pemindaian kode.
Tes tambahan di luar workbook memakai ID `AUTO-<JENIS>-<nomor>` dan dilaporkan terpisah. Penanda: `@pytest.mark.tc("TC-…")`, `@pytest.mark.supp("AUTO-…")`,
judul Cypress/Playwright `[TC-…]`, nama tes Flutter `[AUTO-UNIT-MOB-…]`.

| Ringkasan statis | |
|---|---|
| Test Case sumber terotomasi | 71 dari 71 (8 butuh Docker/ML aktif) |
| Berkas tes | 42 |
| Fungsi/blok tes (sebelum ekspansi parametrize) | ± 207 |
| ID tes tambahan (`AUTO-*`) | Unit 44 (termasuk Flutter), API 39, Integrasi 10, Web UI 5, Mobile UI 1, E2E 2 |

## 8. Hasil validasi di lingkungan penyusunan

| Kelompok | Hasil |
|---|---|
| **Static Validation** | LULUS: `python tools/static_validate.py` — sintaks 54 berkas Python dan 15 berkas JS/TS, import lokal, 70 TC ID terhadap workbook, JSON/YAML, variabel environment, tanpa kredensial hardcoded, struktur folder |
| **Test Executed** | (a) Uji mandiri pelaporan `tools/selftest_reporting.py`: 17 dari 17 pemeriksaan lulus pada **data tiruan** (menguji alat, bukan MyVentory). (b) Tes data `TC-WEB-STOCK-003` dijalankan **manual** (tanpa pytest, karena tidak terpasang) pada `Stock.csv` asli: 3 dari 3 lulus, 76.704 baris, 0 pelanggaran persamaan ledger. Hasil (b) belum tercatat sebagai laporan resmi; jalankan ulang lewat pytest |
| **Test Not Executed** | Seluruh tes backend/API/ML/integrasi/Cypress/Appium/Playwright/Flutter: lingkungan penyusunan tidak punya pytest, SQLAlchemy, Docker, npm, emulator, maupun jaringan |
| **Blocked** | Tidak ada yang ditandai BLOCKED oleh eksekusi; semua berstatus NOT RUN |

### Perkiraan tes yang akan FAIL (dari pembacaan kode, **bukan** hasil eksekusi)

| ID | Tes | Sebab yang diduga |
|---|---|---|
| CR-01 | `TC-WEB-ROLE-003`, `TC-SEC-001` (kasus `stocks.movement`, `stocks.minimum`, `products.supplier`) | Endpoint tidak memakai `admin_required`; dokumen menyebut staf tidak boleh menulis |
| CR-02 | `TC-MOB-FORECAST-003` (bagian Retry) | Tidak ada pesan error forecast dan tombol Retry |
| CR-03 | `TC-MOB-AUTH-005` | `onAuthStateChanged` tidak terhubung ke `AuthController` |
| CR-04 | catatan pada `TC-MOB-AUTH-004` | Profil setelah pemulihan sesi menyimpan respons `/auth/me` yang masih terbungkus `data` |
| CR-06 | `TC-WEB-PROD-005` (UI) | UI tidak punya kontrol hapus produk |
| FND-01 | `AUTO-API-PRED-004` | `horizon_days=abc` memicu 500, bukan 422 |

Tes-tes ini **tidak diubah agar lulus**. Jika pemilik proyek memutuskan perilaku kode yang benar, ubah dokumen/expected result atau perbaiki kode (lihat `docs/clarifications.json`).

## 9. Keterbatasan dan catatan teknis

- **Locator UI.** Web tidak punya `data-testid` dan Mobile tidak punya `Key`; locator memakai id/teks yang ada di kode (`#email`, `#product-search`, `aria-label="Periode"`, teks 'Masuk', 'Log Out', …).
  Appium membaca pohon aksesibilitas Flutter. Jika elemen tidak terlihat, tambahkan `Semantics`/`Key` pada widget utama atau aktifkan semantics pada build uji.
- Dashboard berakhir pada **tanggal transaksi terakhir** (data seed 2025), bukan hari ini; transaksi uji memakai tanggal itu agar jendela tidak bergeser.
- Produk yang dihapus bersifat soft delete dan ledger stok tambah-saja; isolasi bergantung pada stack QA terpisah (reset dengan `qa-down`).
- Metrik ML disimpan in-memory; `api/ml-api/test_ml_metrics_api.py` mereset penghitung sehingga harus dijalankan berurutan dan hanya pada stack QA.
- `TC-API-SYS-002` (bagian 503) butuh instans ML tanpa artefak: `docker compose ... --profile noartifact up -d api-empty` dan `ML_API_EMPTY_URL`.
- Pembuktian bahwa request forecast Mobile membawa parameter outlet hanya tidak langsung (`TC-MOB-FORECAST-002`).
- Fitur notifikasi/push belum punya Test Case di workbook; hanya tes unit `AUTO-UNIT-NOTIF-001` dan pengecekan akses `AUTO-API-ACL-001`.
- Tes Flutter ditulis dari kode Dart yang dibaca, tetapi `flutter`/`dart` tidak tersedia saat penyusunan sehingga belum dikompilasi.

## 10. Pemecahan masalah singkat

| Gejala | Tindakan |
|---|---|
| Banyak tes `BLOCKED: Backend tidak dapat dijangkau` | Jalankan `qa-up`, cek `BACKEND_URL` di `.env`, tunggu seeding |
| `BLOCKED: E2E_ADMIN_...` | Isi kredensial di `.env` / `.env.e2e` |
| `BLOCKED: E2E_ALLOW_DESTRUCTIVE` | Set `1` hanya untuk stack QA |
| `BLOCKED: Dependensi WebFlask belum terpasang` | `pip install -r unit/backend/requirements.txt` |
| Appium: sesi gagal dibuat | Cek emulator (`adb devices`), `ANDROID_UDID`, `APK_PATH`, driver `uiautomator2` |
| `No suitable Python runtime found` saat `py -3.12` | Python 3.12 belum terpasang: `winget install Python.Python.3.12` (atau python.org, centang *Add to PATH*), buka terminal baru |
| `Failed building wheel for psycopg2-binary` / `Microsoft Visual C++ 14.0 required` | Terjadi pada Python terbaru (mis. 3.15) karena versi terkunci tidak punya wheel. Pakai Python 3.12, dan `unit/backend/requirements.txt` versi ini sudah tidak memuat psycopg2 |
| `pytest` tidak dikenali / peringatan 'Scripts not on PATH' | Jalankan lewat `python -m pytest ...` (atau `py -m pytest ...`) |
| Cypress tidak melihat sidebar | Viewport harus ≥ 1024 (sudah 1440×900 di config) |
