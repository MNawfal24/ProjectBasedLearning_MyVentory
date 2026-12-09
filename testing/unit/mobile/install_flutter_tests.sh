#!/usr/bin/env bash
# Menyalin tes Flutter ke Mobile/. Jalankan dari root proyek MyVentory.
set -euo pipefail
SRC="testing/unit/mobile/flutter"
[ -d Mobile ] || { echo "Folder Mobile/ tidak ditemukan. Jalankan dari root proyek."; exit 1; }
mkdir -p Mobile/test Mobile/integration_test
cp -n "$SRC"/test/*.dart Mobile/test/ || true
cp -n "$SRC"/integration_test/*.dart Mobile/integration_test/ || true
if ! grep -q "integration_test" Mobile/pubspec.yaml; then
  echo "PERHATIAN: tambahkan pada dev_dependencies di Mobile/pubspec.yaml:"
  echo "  integration_test:"
  echo "    sdk: flutter"
fi
echo "Selesai. Jalankan: cd Mobile && flutter test"
