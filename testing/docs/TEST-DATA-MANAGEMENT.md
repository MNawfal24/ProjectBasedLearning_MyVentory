# Test Data Management — MyVentory

## Prinsip
1. **Isolasi.** Tes yang menulis data hanya berjalan pada stack QA (`docker compose -p myventory_qa`, database `myventory_qa`, volume sendiri). Tidak pernah ke database pengembangan/produksi.
2. **Pengaman berlapis.** `@pytest.mark.destructive` (pytest), `guard()` (Cypress dan Playwright), dan `require_destructive()` menolak berjalan (BLOCKED) kecuali `E2E_ALLOW_DESTRUCTIVE=1` dan host `BACKEND_URL` ada di `E2E_ALLOWED_HOSTS`. Tes `backend-database` juga menolak database yang namanya tidak memuat `qa` atau `test`.
3. **Kredensial** hanya dari environment (`testing/.env`, `testing/.env.e2e`). Password dan token disamarkan pada log/laporan. Akun staf boleh dibuat sementara (nama berawalan `QA-<run>`; password acak).
4. **Data sendiri.** Setiap tes membuat dan membersihkan datanya (fixture `qa_product`, `temp_staff`, `cleanup`; `createProduct`/`createStaff` di Cypress; `Api.cleanup()` di Playwright). Tes dapat diulang dan tidak saling bergantung.

## Entitas dan pembersihan
| Data | Pembuatan | Pembersihan | Catatan |
|---|---|---|---|
| Akun staf uji | `POST /users` oleh admin | `DELETE /users/{id}` (token ikut dihapus) | Email `qa-<run>-…@myventory.test` |
| Produk uji | `POST /products` (stok awal membuat pergerakan `adjustment`) | `DELETE /products/{id}` = soft delete; baris tetap ada | Isolasi database wajib; reset dengan `qa-down` |
| Transaksi manual | `POST /transactions` dengan `occurred_at` = tanggal data terakhir | `DELETE /transactions/{id}` (stok dikembalikan) | Tanggal di luar rentang menggeser jendela dashboard |
| Pergerakan stok | `POST /stocks/movements` | Pergerakan penyeimbang bila perlu; ledger tambah-saja | Saldo kembali, jejak tetap ada |
| Forecast | Dibaca dari ML API | Tidak ada | Metrik ML di-reset oleh tes metrik (hanya QA) |
| Outlet | Tidak dibuat; memakai SHOP001–SHOP003 dari seed | — | Hanya dibaca |
| Dataset | `ML/data/Stock.csv`, `Transactions.csv` | — | Hanya dibaca |

## Seed QA
`MYVENTORY_SEED=true` mengisi 3 outlet, 94 produk, ± 53.820 struk, dan ledger stok dari `Stock.csv` (rentang 2025-01-02 s.d. 2025-09-30). Stack QA menetapkan akun admin dari `E2E_ADMIN_EMAIL`/`E2E_ADMIN_PASSWORD`. Catatan FND-05: `seed_admin()` mengembalikan password admin ke nilai konfigurasi setiap container dijalankan ulang; dengan `MYVENTORY_SEED=false` admin tidak dibuat sama sekali.

## Langkah reset
`scripts/run.ps1 -Suite qa-down` lalu `-Suite qa-up`. Hapus `testing/reports/raw/*` sebelum putaran baru agar laporan tidak tercampur.
