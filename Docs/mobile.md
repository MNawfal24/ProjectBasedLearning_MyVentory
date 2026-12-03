# Mobile — aplikasi Flutter untuk staf

Aplikasi ini untuk staf kafe: masuk, lihat stok dan produk, lihat ringkasan
penjualan, dan lihat prediksi permintaan. Isinya **tampilan saja**. Semua perubahan
data dilakukan dari dashboard web.

Stack: Flutter 3, Dart 3, Dio untuk HTTP, flutter_secure_storage untuk menyimpan
token, google_fonts untuk tipografi.

## Cara kerja

1. `main.dart` menginisialisasi `InjectionContainer` lalu membaca token tersimpan
   melalui `authController.initialize()`.
2. `AuthGate` di `app.dart` memilih halaman: landing/login bila belum masuk,
   `AppShell` bila sudah.
3. Setiap permintaan HTTP lewat `ApiClient`, yang menempelkan header
   `Authorization: Bearer <token>` dari secure storage.
4. Respons `401` menghapus token dan mengembalikan pengguna ke halaman login.

Login mengirim `client: mobile`. Server menolak akun admin dari jalur ini, jadi
staf memakai akun yang dibuat admin dari menu **Akun**.

## Halaman

| Halaman | Berkas | Isi |
|---|---|---|
| Landing | `pages/auth/landing_page.dart` | Pengantar dan tombol masuk |
| Login | `pages/auth/login_page.dart` | Email dan kata sandi staf |
| Dashboard | `pages/dashboard/dashboard_page.dart` | Penjualan, jumlah produk, stok menipis, total unit |
| Products | `pages/products/products_page.dart` | Daftar produk dengan pencarian dan filter |
| Detail produk | `features/product/presentation/pages/product_detail_page.dart` | Saldo, batas minimum, harga |
| Prediction | `pages/predictions/prediction_page.dart` | Prediksi permintaan per produk dan grafik 7 hari |
| Stock-out | `pages/predictions/stockout_page.dart` | Perbandingan stok dengan prediksi dan saran restock |
| Profile | `pages/profile/profile_page.dart` | Akun yang sedang masuk, notifikasi, dan pengaturan |

Registrasi mandiri sudah dihapus. Halaman `register_page.dart` tidak ada lagi.
Pada detail produk, staf dapat mencatat stok masuk maupun stok keluar melalui
API yang sama dengan web.

## Struktur kode

```
Mobile/lib/
├── main.dart                  titik masuk
├── app.dart                   AuthGate dan AppShell (bottom navigation)
├── injection_container.dart   perakitan dependensi
├── core/
│   ├── config/api_config.dart base URL
│   ├── network/api_client.dart Dio + token + penanganan 401
│   ├── storage/token_storage.dart
│   ├── controllers/auth_controller.dart
│   ├── models/api_exception.dart
│   └── app_state.dart         instance authController global
├── features/
│   ├── auth/                  datasource, repository
│   ├── product/               entity, repository, usecase, halaman
│   └── prediction/            datasource proxy ML, usecase
├── pages/                     dashboard, products, predictions, profile, auth
├── widgets/                   tema, kartu, navigasi bawah
└── data/mock_data.dart        InventoryStore (nama lama, isinya API)
```

`data/mock_data.dart` menyimpan nama berkas yang menyesatkan: `InventoryStore` di
dalamnya tidak lagi berisi data contoh, melainkan memuat produk, ringkasan
dashboard, outlet, dan prediksi dari API.

## Data yang ditampilkan

| Kebutuhan | Endpoint |
|---|---|
| Profil | `GET /api/v1/auth/me` |
| Daftar outlet | `GET /api/v1/outlets` |
| Produk + stok + batas minimum | `GET /api/v1/products` |
| Detail produk | `GET /api/v1/products/{id}` |
| Stok menipis | `GET /api/v1/products` lalu disaring di klien |
| Ringkasan dashboard | `GET /api/v1/dashboard/summary` |
| Prediksi permintaan | `GET /api/v1/predictions/demand-forecast` |
| Prediksi stok | `GET /api/v1/predictions/stock` |
| Daftar perangkat push | `POST /api/v1/push-devices`, `DELETE /api/v1/push-devices` |

## Push notification stok rendah

Mobile menerima push notification Firebase Cloud Messaging (FCM) saat saldo
stok turun dari atas ke batas stok. Batas yang dipakai adalah nilai `Low (notif)`
di pengaturan perangkat atau batas minimum produk dari server (mana yang lebih
tinggi). Mengubah batas minimum produk hingga melewati saldo saat ini juga
memicu notifikasi. Saat aplikasi aktif, notifikasi ditampilkan sebagai notifikasi
sistem; saat aplikasi di latar belakang atau tertutup, Android menampilkannya
melalui FCM.

Dashboard web yang sedang terbuka memeriksa peringatan stok setiap 10 detik dan
menampilkan toast ketika stok turun melewati batas minimum produk. Karena
notifikasi web ini memakai polling, tab browser harus tetap terbuka. Pergerakan
stok dari web maupun mobile dicatat melalui `StockLedger`, sehingga penurunan
dari salah satu aplikasi dapat memicu peringatan di aplikasi lainnya.

Untuk mengaktifkannya:

1. Buat proyek Firebase dan daftarkan aplikasi Android dengan application ID
   `com.example.myventory`.
2. Simpan `google-services.json` sebagai `Mobile/android/app/google-services.json`.
   Gradle hanya mengaktifkan plugin Google Services jika file ini tersedia.
3. Aktifkan Firebase Cloud Messaging API, buat service account dengan izin
   mengirim FCM, lalu salin file JSON kredensial secara aman ke container Web,
   misalnya dengan `docker compose cp <file-kredensial> web:/var/www/html/storage/app/firebase-service-account.json`.
   Jangan commit file kredensial.
4. Atur `FCM_PROJECT_ID` pada `.env` root. `FCM_CREDENTIALS` default-nya menunjuk
   ke lokasi file di atas; ganti nilainya jika memakai lokasi lain.
5. Jalankan migrasi database, rebuild aplikasi Android, lalu izinkan notifikasi
   saat diminta aplikasi.

Push hanya dikirim saat saldo melewati batas, agar satu produk tidak mengirim
ulang notifikasi untuk setiap perubahan stok selama masih di bawah batas.

## Uji notifikasi lintas perangkat

1. Pastikan laptop server menjalankan backend dengan migrasi terbaru, konfigurasi
   Firebase aktif, dan alamat backend dapat diakses melalui HTTPS atau jaringan
   LAN yang sama.
2. Buat APK baru menggunakan alamat backend tersebut, lalu pasang di HP penguji.
   HP harus memiliki internet, akun staf, dan izin notifikasi.
3. Buka dashboard web di laptop penguji dan masuk sebagai admin.
4. Pilih produk dengan stok di atas batas minimum. Kurangi stok dari web sampai
   batas terlewati: mobile menerima push. Ulangi dengan mengurangi stok dari
   mobile: web yang sedang terbuka menampilkan toast dalam paling lama sekitar
   10 detik.

Prediksi diambil sekali per produk saat halaman prediksi dibuka, lalu disimpan di
`InventoryStore`. Bila layanan ML belum siap, nilai prediksi menjadi `0` dan
halaman lain tetap berjalan.

## Base URL

Default `http://10.0.2.2:8080/api/v1`, yaitu alamat host dari dalam emulator
Android pada port Laravel. Ubah saat build:

```bash
# emulator
flutter run --dart-define=API_BASE_URL=http://10.0.2.2:8080/api/v1

# perangkat fisik, IP LAN komputer
flutter run --dart-define=API_BASE_URL=http://192.168.1.10:8080/api/v1

# demo lewat internet
flutter run --dart-define=API_BASE_URL=https://<domain>.ngrok-free.app/api/v1
```

Port `8000` adalah FastAPI dan tidak dipakai aplikasi ini. Android manifest sudah
memuat `usesCleartextTraffic="true"`, jadi HTTP lokal diizinkan. Header
`ngrok-skip-browser-warning` dipasang agar halaman peringatan ngrok tidak muncul.

## Pengujian

```bash
cd Mobile && flutter test
```

- `test/widget_test.dart` memeriksa alur login sampai logout.
- `test/prediction_page_test.dart` memakai `InventoryStore` tiruan untuk menguji
  kondisi memuat, kosong, dan berisi.
