# E2E (Playwright)

| Berkas | Test Case / ID | Alur |
|---|---|---|
| `tests/stock-sales-dashboard.spec.ts` | TC-WEB-DASH-004 | Ringkasan awal → simpan transaksi lewat UI → refresh dashboard → angka bertambah tepat 1 transaksi |
| `tests/admin-flow.spec.ts` | AUTO-E2E-001 | Login → tambah produk → stok masuk → penjualan → saldo & dashboard → forecast → logout |
| `tests/roles.spec.ts` | AUTO-E2E-002 | Staf ditolak di web; token staf 403 pada fungsi admin; admin melihat menu Akun |

Hasil akhir diperiksa di UI **dan** lewat API (`APIRequestContext`). Transaksi uji memakai tanggal data terakhir agar jendela
dashboard tidak bergeser. Semua data berawalan `QA-<run>` dan dibersihkan pada blok `finally`. Pengaman `guard()` menandai tes
sebagai BLOCKED bila kredensial kosong, `E2E_ALLOW_DESTRUCTIVE` bukan 1, atau host tidak ada di `E2E_ALLOWED_HOSTS`.

Jalankan dari `testing/e2e`: `npm install`, `npx playwright install chromium`, `npx playwright test`.
