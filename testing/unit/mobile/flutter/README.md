# Tes Flutter (unit, widget, integration_test)

Berkas di folder ini **belum** berada di `Mobile/`. Pasang dengan:

```powershell
# dari root proyek MyVentory
powershell -ExecutionPolicy Bypass -File testing/unit/mobile/install_flutter_tests.ps1
```
```bash
bash testing/unit/mobile/install_flutter_tests.sh
```

Skrip menyalin `test/` ke `Mobile/test/` dan `integration_test/` ke `Mobile/integration_test/` (tanpa menimpa berkas yang sudah ada)
dan memberi tahu bila `Mobile/pubspec.yaml` perlu baris `integration_test` pada `dev_dependencies`:

```yaml
dev_dependencies:
  integration_test:
    sdk: flutter
```

Jalankan (dari folder `Mobile/`): `flutter test` untuk unit/widget, dan `flutter test integration_test -d <emulator>` untuk integration_test.
Untuk dimasukkan ke laporan terpadu: `flutter test --reporter json > ../testing/reports/raw/flutter-unit.json`.
Nama tes memuat `[AUTO-UNIT-MOB-xxx]` agar penggabung laporan mengenalinya. Ini tes **unit/widget**; Appium (folder `appium/`) bukan unit test.
