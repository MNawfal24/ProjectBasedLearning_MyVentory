# Mobile — aplikasi Flutter untuk staf

Aplikasi ini untuk staf kafe: masuk, lihat stok dan produk, lihat ringkasan
penjualan, lihat forecast penjualan, mencatat stok masuk, dan memperbarui info
supplier. Data diambil dari API backend.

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
| Dashboard | `pages/dashboard/dashboard_page.dart` | Penjualan, jumlah produk, stok menipis, total unit, forecast di kartu Sales Analytics |
| Products | `pages/products/products_page.dart` | Daftar produk dengan pencarian dan filter |
| Detail produk | `features/product/presentation/pages/product_detail_page.dart` | Saldo, batas minimum, harga, stok masuk, supplier |
| Sales forecast | `pages/dashboard/dashboard_page.dart` (kartu Sales Analytics) | Forecast 7 hari model global, agregat atau per outlet |
| Inventory threshold | `pages/profile/inventory_threshold_page.dart` | Batas minimum stok per produk per outlet |
| Profile | `pages/profile/profile_page.dart` | Akun yang sedang masuk dan tombol keluar |

Registrasi mandiri sudah dihapus. Halaman `register_page.dart` tidak ada lagi.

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
│   ├── product/               entity, repository, halaman
│   └── prediction/            datasource proxy ML
├── pages/                     dashboard, products, profile, auth
├── widgets/                   tema, kartu, navigasi bawah
└── data/inventory_store.dart  state dan akses data Mobile
```

Mobile hanya menggunakan `InventoryStore` sebagai state untuk produk, stok,
outlet, ringkasan dashboard, dan sales forecast dari API.

## Data yang ditampilkan

| Kebutuhan | Endpoint |
|---|---|
| Profil | `GET /api/v1/auth/me` |
| Daftar outlet | `GET /api/v1/outlets` |
| Produk + stok + batas minimum | `GET /api/v1/products` |
| Detail produk | `GET /api/v1/products/{id}` |
| Stok menipis | `GET /api/v1/products` lalu disaring di klien |
| Ringkasan dashboard | `GET /api/v1/dashboard/summary` |
| Sales forecast | `GET /api/v1/predictions/sales-forecast` |
| Stok masuk | `POST /api/v1/stocks/movements` |
| Info supplier | `PATCH /api/v1/products/{id}/supplier` |

Sales forecast digabung ke satu grafik di kartu Sales Analytics: data aktual
(lengenda `Aktual`) lalu 7 hari prediksi (`Prediksi`, garis solid abu) pada garis
waktu yang sama. Scope mengikuti outlet yang dipilih: `All Outlets` memakai
agregat semua outlet, outlet tertentu memakai kode outlet itu. Forecast hanya
dimuat ulang ketika scope berubah atau percobaan sebelumnya gagal. Bila layanan
ML belum siap, grafik hanya menampilkan data aktual.

## Base URL

Default `http://10.0.2.2:8080/api/v1`, yaitu alamat host dari dalam emulator
Android pada port backend. Ubah saat build:

```bash
# emulator
flutter run --dart-define=API_BASE_URL=http://10.0.2.2:8080/api/v1

# perangkat fisik, IP LAN komputer
flutter run --dart-define=API_BASE_URL=http://192.168.1.10:8080/api/v1

# demo lewat internet
flutter run --dart-define=API_BASE_URL=https://<domain>.ngrok-free.app/api/v1
```

Port `8000` adalah FastAPI internal dan tidak dipakai aplikasi ini. Android
manifest sudah memuat `usesCleartextTraffic="true"`, jadi HTTP lokal diizinkan. Header
`ngrok-skip-browser-warning` dipasang agar halaman peringatan ngrok tidak muncul.

## Pengujian

Belum ada berkas test di `Mobile/test`. Jalankan pemeriksaan statis dengan:

```bash
cd Mobile && flutter analyze
```

## Notifikasi push (FCM)

Aplikasi mobile memakai Firebase Cloud Messaging. Perangkat mendaftarkan
Firebase Installation ID (FID) ke backend saat staf sudah masuk; backend yang
mengirim notifikasi lewat FCM HTTP v1.

### Yang dikirim otomatis

- Stok produk melewati batas minimum: `safe -> low` mengirim **Stok menipis**.
- Stok habis: `safe -> out` atau `low -> out` mengirim **Stok habis**.
- Notifikasi stok dikirim ke **semua perangkat** staf.
- Tidak ada notifikasi berulang selama stok tetap di bucket yang sama, dan
  restock tidak mengirim notifikasi.

### Pesan custom dari admin

Admin mengirim pesan dari menu **Notifikasi** di dashboard web. Tujuannya bisa
**semua perangkat** atau **satu pengguna** tertentu. Pesan juga tersimpan dan
tampil di halaman Notifikasi mobile.

### Endpoint

| Kebutuhan | Endpoint |
|---|---|
| Daftar/ubah perangkat | `POST /api/v1/push-devices` |
| Hapus perangkat (logout/notifikasi mati) | `DELETE /api/v1/push-devices` |
| Daftar perangkat (admin) | `GET /api/v1/push-devices` |
| Daftar notifikasi | `GET /api/v1/notifications` |
| Tandai sudah dibaca | `POST /api/v1/notifications/read` |
| Kirim pesan custom (admin) | `POST /api/v1/notifications` |

### Konfigurasi server

Letakkan service account Firebase di `secrets/firebase-service-account.json`.
File ini **bukan** `google-services.json`; yang terakhir hanya konfigurasi client
Android dan tetap berada di `Mobile/android/app/google-services.json`. Keduanya
tidak di-commit dan sudah dikecualikan oleh `.gitignore`.

```env
FCM_ENABLED=true
FCM_PROJECT_ID=myventory-27734
FCM_CREDENTIALS=/run/secrets/firebase-service-account.json
```

Docker Compose memasang folder `./secrets` sebagai read-only. Bila service
account belum ada, notifikasi tetap tersimpan tetapi push tidak dikirim.

### Status belum dibaca

`GET /api/v1/notifications` mengembalikan `is_read` per baris dan
`meta.unread` berisi jumlah notifikasi yang belum dibaca. Halaman Notifikasi
mobile menampilkan semua pesan (stok dan admin) dengan penanda titik biru untuk
yang belum dibaca. Saat halaman ditutup, perangkat memanggil
`POST /api/v1/notifications/read` dengan `{"all": true}` sehingga badge lonceng
di Dashboard dan Profile ikut hilang. Untuk menandai sebagian, kirim
`{"ids": [1, 2]}`.

### Android

- `applicationId` dan namespace: `com.myventory.myventory`.
- `google-services.json` harus memakai package yang sama.
- `google-services.json` **tidak di-commit** (berisi API key). Unduh dari
  Firebase Console dan letakkan di `Mobile/android/app/google-services.json`;
  contoh struktur ada di `Mobile/android/app/google-services.json.example`.
- Batasi API key Android ke package `com.myventory.myventory` di Google Cloud
  Console agar tidak dapat dipakai aplikasi lain.
- Izin `POST_NOTIFICATIONS` dan meta-data
  `firebase_messaging_installation_id_enabled` sudah dipasang.
