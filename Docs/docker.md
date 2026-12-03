# docker — cara seluruh sistem dijalankan

Folder ini berisi semua yang dibutuhkan untuk menyalakan MyVentory dengan Docker
Compose, plus skrip verifikasi antarmuka.

## Tiga service

Didefinisikan di `docker-compose.yml` di root repo.

| Service | Image | Port | Kapan jalan |
|---|---|---|---|
| `db` | `postgres:16-alpine` | 5432 | selalu |
| `web` | `Docker/webflask/Dockerfile` | 8080 | selalu |
| `api` | `API/Dockerfile` | internal saja | selalu |
| `test` | `Docker/webflask/Dockerfile` | - | profil `test`, sekali jalan |

`db` punya healthcheck dan `start_period` 30 detik karena pemulihan setelah crash
pada volume besar bisa memakan beberapa detik. `web` menunggu `db` sehat sebelum
start, jadi tidak ada pembuatan skema yang gagal karena database belum siap.

## Isi folder

```
Docker/
├── db/init-test-database.sql   membuat database myventory_test sekali, saat volume kosong
├── webflask/
│   ├── Dockerfile              dua stage: aset frontend, lalu runtime Python
│   └── entrypoint.sh           tunggu DB, seed, lalu jalankan gunicorn
└── verify/
    └── click_through.py        uji klik-tembus dashboard dengan Playwright
```

## Alur start container web

`Docker/webflask/entrypoint.sh` menjalankan urutan berikut:

1. Menunggu PostgreSQL menerima koneksi.
2. Membuat skema database bila belum ada.
3. Mengimpor `ML/data/Transactions.csv` bila `MYVENTORY_SEED=true` dan tabel
   transaksi masih kosong.
4. Menyerahkan proses ke gunicorn di port 8000.

Seeder melewati impor pada boot berikutnya, jadi restart tidak menggandakan data.

## Stage Dockerfile web

| Stage | Isi | Dipakai |
|---|---|---|
| `assets` | Node 22, `npm ci`, `npm run build` | hasilnya disalin ke runtime |
| `runtime` | Python 3.12, dependensi, kode aplikasi, aset hasil build | service `web` |

Container berjalan sebagai pengguna non-root.

## Volume dan jaringan

| Nama | Isi |
|---|---|
| `db-data` | data PostgreSQL; `down -v` menghapusnya |

`api` hanya dapat dijangkau `web` lewat nama layanan `api:8000` di jaringan
internal Compose. Port-nya tidak dipublikasikan supaya layanan tanpa autentikasi
itu tidak terbuka dari luar.

## Konfigurasi

Semua variabel punya nilai default di compose, jadi `.env` opsional.

| Variabel | Default | Keterangan |
|---|---|---|
| `WEB_PORT` | `8080` | port dashboard di host |
| `DB_DATABASE` | `myventory` | nama database |
| `DB_USERNAME`, `DB_PASSWORD` | `myventory` | kredensial |
| `DB_PORT_FORWARD` | `5432` | port PostgreSQL di host |
| `SECRET_KEY` | `dev-myventory-change-me` | ganti sebelum deploy |
| `MYVENTORY_SEED` | `true` | impor CSV saat boot pertama |

`web` menerima `ML_API_URL` dan `ML_TIMEOUT` untuk memanggil API.

## Perintah

```bash
docker compose up -d --build          # nyalakan semua
docker compose down                   # hentikan
docker compose down -v                # hentikan dan hapus data

docker compose --profile test run --rm test     # jalankan tes
```

## Verifikasi antarmuka

`Docker/verify/click_through.py` membuka dashboard dengan browser sungguhan,
menelusuri filter periode, filter outlet, pencarian, form penjualan, form stok,
form produk, dan tombol tema, lalu mencatat error konsol serta menyimpan tangkapan
layar ke `Docker/verify/shots/`.

```bash
python3 Docker/verify/click_through.py http://localhost:8080
```

Skrip ini butuh Playwright di host, bukan di dalam image.
