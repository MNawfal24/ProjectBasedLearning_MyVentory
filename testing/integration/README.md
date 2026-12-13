# Integration Testing
`backend-database/` (psycopg2 ke `DB_TEST_URL`), `backend-ml/` (backend → ML → model, termasuk ML dimatikan lewat Docker),
`web-backend/` (sesi cookie + CSRF), `mobile-backend/` (kontrak data Web→Backend→DB→Mobile), `deployment/` (Docker Compose, seeding, persistensi, port).
Fixture Docker (`compose`, `wait_for`, `base_config`) ada di `conftest.py` root. Tes yang me-restart layanan bersifat destruktif dan hanya jalan di stack QA.
