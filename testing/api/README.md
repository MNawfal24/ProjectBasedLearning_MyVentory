# API Testing
`backend-api/` menguji `/api/v1` (WebFlask); `ml-api/` menguji ML API; `collections/` berisi koleksi Postman/Newman
(`newman run myventory.postman_collection.json -e <environment>`; isi `admin_email` dan `admin_password` sendiri).
Tes tulis memerlukan stack QA dan `E2E_ALLOW_DESTRUCTIVE=1`. Kasus yang ditandai `CR-01` sengaja mengikuti dokumen dan diperkirakan FAIL.
