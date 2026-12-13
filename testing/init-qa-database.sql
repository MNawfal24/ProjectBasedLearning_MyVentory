-- Database khusus stack QA. Dipanggil sekali oleh entrypoint PostgreSQL
-- ketika volume database masih kosong. Pada volume lama, buat database ini
-- satu kali secara manual (lihat README.md).
SELECT 'CREATE DATABASE myventory_qa OWNER myventory'
WHERE NOT EXISTS (
    SELECT 1 FROM pg_database WHERE datname = 'myventory_qa'
)\gexec
