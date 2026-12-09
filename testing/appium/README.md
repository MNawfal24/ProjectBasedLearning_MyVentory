# Mobile UI Testing (Appium)
UI automation Android (UiAutomator2), bukan unit test. Struktur: `config/` (capabilities), `pages/` (Page Object), `tests/`.
Bangun APK ke backend QA, jalankan `appium`, lalu `pytest appium`. Setiap tes memulai aplikasi bersih (`mobile: clearApp`) dan menyimpan screenshot + page source saat gagal.
Locator = teks pada pohon aksesibilitas Flutter yang terverifikasi di kode Dart; tidak ada ID karangan.
