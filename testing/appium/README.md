# MyVentory Appium UI Testing 

Semua file dan perubahan dalam folder ini ditujukan untuk pengujian UI Android menggunakan Appium. Kode aplikasi di folder `Mobile` tidak diubah.

## Run

Dari root proyek:

```bash
python -m pip install -r testing/appium/requirements.txt
python -m pytest testing/appium --collect-only -q
python -m pytest testing/appium -v --tb=short
```

Appium Server harus aktif pada `127.0.0.1:4723`, emulator terhubung (`adb devices`), backend QA aktif, dan `APK_PATH` pada konfigurasi pengujian menunjuk ke APK aplikasi yang sedang diuji.

## Batasan yang sudah diketahui dari run emulator

- CR-02: pesan error dan kontrol Retry forecast belum tampil pada UI.
- Forecast API mengembalikan tanggal 2025-10-01 s.d. 2025-10-07, sedangkan data aktual terakhir yang terlihat adalah 2026-12-06.
- CR-03: respons 401 belum mengembalikan AppShell ke Login.
- CR-04: email tidak tampil setelah restore sesi (`Staff · -`).
- Detail produk pernah menunjukkan stock 0, sedangkan API untuk product/outlet yang sama menunjukkan stock 1. Periksa sumber objek detail/cache outlet pada implementasi Mobile.

Pengujian emulator harus dijalankan pada mesin proyek. Pemeriksaan sintaks lokal bukan bukti bahwa seluruh kasus fungsional lulus.
