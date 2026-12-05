# Cara menjalankan MyVentory

Panduan ini menjelaskan cara menjalankan seluruh project dari nol: database,
backend + dashboard web, layanan prediksi, dan aplikasi mobile.

## Yang dibutuhkan

| Alat | Versi | Dipakai untuk |
|---|---|---|
| Docker + Docker Compose | terbaru | database, backend, dashboard, layanan ML |
| Flutter SDK | 3.x (Dart 3) | aplikasi mobile |
| Android Studio / emulator | terbaru | menjalankan aplikasi mobile |
| Git | terbaru | mengambil source |

Tanpa Docker, backend Flask dan PostgreSQL bisa dijalankan manual (lihat bagian
**Menjalankan tanpa Docker** di bawah).

## 1. Siapkan environment

```bash
git clone <url-repo> ProjectBasedLearning_MyVentory
cd ProjectBasedLearning_MyVentory
cp .env.example .env
```

Buka `.env` dan sesuaikan bila perlu. Nilai bawaan sudah cukup untuk lokal.

## 2. Jalankan backend, database, dan dashboard

```bash
docker compose up -d --build
```

Perintah ini menyalakan:

| Service | Port | Isi |
|---|---|---|
| `db` | 5432 | PostgreSQL |
| `web` | 8080 | API + dashboard web |
| `api` | 8000 (internal) | layanan prediksi |

Saat pertama kali berjalan, entrypoint akan:

1. menunggu database siap,
2. membuat skema (`flask init-db`),
3. mengimpor data contoh dari `ML/data/` (sekitar 11 detik),
4. membuat akun admin.

Cek status:

```bash
docker compose ps
docker compose logs -f web
```

Buka dashboard di `http://localhost:8080`.

Login admin:

```
Email    : admin@myventory.com
Password : admin123
```

Impor data hanya terjadi sekali. Boot berikutnya melewati seeding.

## 3. Siapkan akun staf untuk mobile

Registrasi publik sudah dihapus. Akun staf dibuat dari dashboard:

1. Masuk sebagai admin.
2. Buka menu **Akun**.
3. Klik **Tambah akun mobile**.
4. Isi nama, email, dan kata sandi (minimal 8 karakter).

Akun inilah yang dipakai untuk login di aplikasi mobile.

## 4. Jalankan aplikasi mobile

```bash
cd Mobile
flutter pub get
flutter run --dart-define=API_BASE_URL=http://10.0.2.2:8080/api/v1
```

`10.0.2.2` adalah alamat host dari dalam emulator Android.

| Perangkat | Nilai `API_BASE_URL` |
|---|---|
| Emulator Android | `http://10.0.2.2:8080/api/v1` |
| HP fisik di LAN yang sama | `http://<IP-komputer>:8080/api/v1` |
| Demo lewat internet | `https://<domain>.ngrok-free.app/api/v1` |

Cari IP komputer dengan `ip addr` atau `ifconfig`. HP dan komputer harus berada
di jaringan yang sama.

Contoh HP fisik:

```bash
flutter run --dart-define=API_BASE_URL=http://192.168.1.10:8080/api/v1
```

Port `8000` adalah layanan ML internal dan tidak dipakai mobile. Mobile selalu
memanggil port `8080` lewat `/api/v1`.

## 5. Aktifkan notifikasi push (opsional)

Notifikasi push memakai Firebase Cloud Messaging. Ada dua file berbeda:

| File | Lokasi | Kegunaan | Commit? |
|---|---|---|---|
| `google-services.json` | `Mobile/android/app/` | konfigurasi client Android | tidak |
| `firebase-service-account.json` | `secrets/` | kredensial backend untuk kirim FCM | tidak |

Keduanya berisi kredensial, jadi sudah masuk `.gitignore`. Untuk membuat
`google-services.json`, unduh dari Firebase Console → **Project settings** →
**Your apps** → Android app → **google-services.json**, lalu letakkan di
`Mobile/android/app/google-services.json`. Template kosong tersedia di
`Mobile/android/app/google-services.json.example`.

Batasi API key Android di Google Cloud Console (Application restrictions →
Android apps, isi package `com.myventory.myventory` dan SHA-1 rilis) agar kunci
tidak bisa dipakai aplikasi lain.

Langkah backend:

1. Buka Firebase Console → **Project settings** → **Service accounts**.
2. Klik **Generate new private key**.
3. Simpan file sebagai `secrets/firebase-service-account.json`.

Docker Compose sudah memasang `./secrets` ke `/run/secrets` (read-only) dan
membaca variabel:

```env
FCM_ENABLED=true
FCM_PROJECT_ID=myventory-27734
FCM_CREDENTIALS=/run/secrets/firebase-service-account.json
```

Tanpa service account, aplikasi tetap berjalan; notifikasi hanya tersimpan di
riwayat tanpa dikirim sebagai push.

## 6. Mengirim notifikasi dari dashboard

1. Login sebagai admin.
2. Buka menu **Notifikasi**.
3. Isi judul dan pesan.
4. Pilih tujuan: **Semua perangkat** atau **Pengguna tertentu**.
5. Klik **Kirim notifikasi**.

Notifikasi stok menipis dan habis dikirim otomatis ke semua perangkat ketika
stok melewati batas minimum. Badge merah pada lonceng menandakan notifikasi
yang belum dibaca. Badge disegarkan saat aplikasi dibuka, saat kembali ke
foreground, saat pindah ke tab Dashboard, setiap 20 detik, dan saat push masuk.

## 7. Menjalankan layanan prediksi ML

Layanan ML sudah ikut compose. Bila ingin menjalankannya terpisah:

```bash
docker compose --profile api up -d
```

Cek kesehatan:

```bash
curl http://localhost:8000/health
curl http://localhost:8000/ready
```

Bila artefak model tidak tersedia, endpoint prediksi menjawab `503` dan fitur
lain tetap berjalan.

## 8. Menjalankan test

Backend:

```bash
cd WebFlask
python -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
pytest -q
```

Atau lewat Docker:

```bash
docker compose --profile test run --rm test
```

Mobile:

```bash
cd Mobile
flutter analyze
```

Build APK:

```bash
cd Mobile
flutter build apk --debug
```

## 9. Build ulang aset dashboard

Aset Vue dibangun otomatis di dalam image Docker. Untuk pengembangan lokal
tanpa Docker:

```bash
cd WebFlask
npm install
npm run build     # hasil ke static/dist
```

## Menjalankan tanpa Docker

Butuh PostgreSQL yang sudah berjalan dan database `myventory`.

```bash
cd WebFlask
python -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt

export DATABASE_URL="postgresql+psycopg2://myventory:myventory@127.0.0.1:5432/myventory"
export SECRET_KEY="dev-myventory-change-me"

flask --app wsgi init-db
flask --app wsgi seed
gunicorn --bind 0.0.0.0:8080 wsgi:app
```

Lalu jalankan mobile dengan `API_BASE_URL` menuju `http://<host>:8080/api/v1`.

## Perintah harian

```bash
docker compose ps                     # status service
docker compose logs -f web            # log backend
docker compose up -d --build          # terapkan perubahan kode
docker compose down                   # hentikan
docker compose down -v                # hentikan dan hapus data (reset)
```

## Masalah umum

| Gejala | Penyebab | Solusi |
|---|---|---|
| Mobile gagal konek | salah `API_BASE_URL` | pakai `10.0.2.2` untuk emulator, IP LAN untuk HP |
| Login mobile ditolak | memakai akun admin | buat akun staf dari menu Akun |
| Push tidak masuk | service account belum ada | taruh file di `secrets/` lalu `docker compose up -d` |
| Data contoh tidak muncul | seeding sudah pernah jalan | `docker compose down -v` lalu `up` lagi |
| Perubahan UI web tidak muncul | aset belum di-build | `docker compose up -d --build` |
| Tabel baru tidak ada | skema lama | entrypoint menjalankan `init-db`; restart `web` |
