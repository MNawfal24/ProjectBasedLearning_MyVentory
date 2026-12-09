# Laporan QA Akhir MyVentory — Template

> Isi hanya dari hasil eksekusi nyata (`reports/results.json`). Jangan mengubah status agar laporan tampak baik.

| | |
|---|---|
| Versi aplikasi / commit | |
| Tanggal eksekusi | |
| Lingkungan | (mis. qa-local, Docker Compose project `myventory_qa`) |
| Penguji | |
| Sumber hasil | `reports/results.json`, `reports/report.html`, `reports/results.xlsx` |

## 1. Ringkasan
| Total TC | PASS | FAIL | BLOCKED | SKIPPED | NOT RUN | Pass rate (dari dieksekusi) | Pass rate (dari total) |
|---|---|---|---|---|---|---|---|
| 71 | | | | | | | |

Tes tambahan (`AUTO-*`): dieksekusi ___ / ___; PASS ___ / FAIL ___ / BLOCKED ___.

## 2. Hasil menurut jenis pengujian
| Jenis | PASS | FAIL | BLOCKED | SKIPPED | Catatan |
|---|---|---|---|---|---|
| Unit | | | | | |
| API | | | | | |
| Integrasi | | | | | |
| Web UI (Cypress) | | | | | |
| Mobile UI (Appium) | | | | | |
| E2E (Playwright) | | | | | |

## 3. Pemisahan hasil
- **Static validation:** `python tools/static_validate.py` → ____
- **Test executed:** ____
- **Test not executed / NOT RUN:** ____ (alasan)
- **Blocked:** ____ (alasan: layanan mati, kredensial kosong, emulator tidak ada, …)

## 4. Defect
| Defect ID | Test Case | Severity | Ringkasan | Bukti | Status |
|---|---|---|---|---|---|
| | | | | `reports/evidence/…` | |

## 5. Perbedaan dokumen vs kode (CR) yang memengaruhi hasil
| CR | Test Case terdampak | Hasil | Keputusan pemilik proyek |
|---|---|---|---|
| CR-01 … CR-06 | | | |

## 6. Risiko dan keterbatasan
(Salin dari README bagian 9 dan tambahkan temuan eksekusi.)

## 7. Kesimpulan dan rekomendasi
Kriteria keluar (TEST-STRATEGY 1.5): semua TC prioritas Tinggi dieksekusi; ≥ 95% lulus; tidak ada defect Kritis/Tinggi terbuka tanpa keputusan tertulis; setiap CR punya status.
