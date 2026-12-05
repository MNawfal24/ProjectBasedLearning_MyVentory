# MyVentory

**Sistem inventori pintar untuk kafe dan UMKM.** MyVentory menyatukan catatan
penjualan kasir, saldo stok per outlet, dan prediksi permintaan dalam satu tempat.

Pemilik kafe biasanya tahu berapa yang terjual kemarin, tapi tidak tahu berapa yang
harus dipesan besok. MyVentory membaca riwayat penjualan, menyusun saldo stok dari
data itu, lalu memperkirakan permintaan, jam sibuk, dan risiko kehabisan stok —
sehingga keputusan restock tidak lagi menebak.

## Siapa memakai apa

| Aplikasi | Pengguna | Kemampuan |
|---|---|---|
| Dashboard web | Admin / pemilik | Melihat seluruh angka, mencatat penjualan, mengatur stok dan batas minimum, mengelola produk dan akun staf |
| Aplikasi mobile | Staf | Masuk, melihat stok, produk, ringkasan penjualan, dan prediksi permintaan |

Dashboard dan aplikasi mobile memakai data yang sama, jadi angka di ponsel dan di
browser selalu konsisten.

## Yang bisa dilihat

- KPI periode: penjualan bersih, jumlah transaksi, rata-rata per struk, item terjual
  — lengkap dengan pembanding periode sebelumnya.
- Tren penjualan harian, jam tersibuk, pola hari, dan metode pembayaran.
- Saldo stok per outlet x produk dengan status aman, menipis, atau habis.
- Prediksi permintaan per produk, kebutuhan stok, dan saran jumlah pesan ulang.
- Riwayat pergerakan stok: masuk, keluar, penjualan, dan penyesuaian stok opname.

Semua angka dihitung dari data yang tersimpan, tidak ada nilai contoh di layar.

Panduan lengkap langkah demi langkah (backend, dashboard, mobile, dan notifikasi)
ada di [Docs/run.md](Docs/run.md).

## Menjalankan dengan Docker

Hanya butuh Docker dan Docker Compose. Seluruh aplikasi berjalan di dalam container,
tidak perlu memasang bahasa pemrograman, database, atau alat build apa pun di komputer.

```bash
cp .env.example .env
docker compose up -d --build
```

Buka `http://localhost:8080`. Saat pertama kali berjalan, data contoh
`ML/data/Transactions.csv` diimpor otomatis (sekitar 11 detik). Impor dilewati pada
boot berikutnya.

Masuk sebagai `admin@myventory.com` / `admin123`, lalu buat akun staf dari menu
**Akun** untuk dipakai di aplikasi mobile.

Perintah lain:

```bash
docker compose logs -f web        # lihat log aplikasi
docker compose down               # hentikan semua container
docker compose down -v            # hentikan dan hapus data
docker compose up -d --build      # terapkan perubahan kode
```

Sebelum dipakai di server publik, ganti `SECRET_KEY` dan password database pada
`.env`. Untuk mengosongkan data contoh, set `MYVENTORY_SEED=false` sebelum boot
pertama.

## Catatan data

Data transaksi berasal dari ekspor kasir apa adanya (2025-01-02 sampai 2025-09-30).
Saldo stok diimpor dari `ML/data/Stock.csv` yang dibentuk dari penjualan itu, jadi
statusnya simulasi ledger — bukan hasil stock opname. Bila artefak model prediksi
belum tersedia, fitur prediksi menjawab tidak tersedia dan fitur lain tetap berjalan.

## Lisensi

Dirilis di bawah [MIT License](LICENSE).

## Kredit

Dibuat sebagai proyek *Project Based Learning* Semester 5, Politeknik Negeri Malang.

Terima kasih kepada para kontributor:

| Kontributor | GitHub |
|---|---|
| Vanesa Mardiana Putri | [@vanesamrd](https://github.com/vanesamrd) |
| M. Nawfal Mawla Azhar | [@MNawfal24](https://github.com/MNawfal24) |
| Arya Bayu Samodra | [@bavucadoz](https://github.com/bavucadoz) |
| Radit Firansah | [@Raditfiransah](https://github.com/Raditfiransah) |
| Raya Rabbani | [@RayaRabbani129](https://github.com/RayaRabbani129) |

Repositori: [MNawfal24/ProjectBasedLearning_MyVentory](https://github.com/MNawfal24/ProjectBasedLearning_MyVentory)

Data transaksi yang dipakai bersifat contoh untuk keperluan pembelajaran.
