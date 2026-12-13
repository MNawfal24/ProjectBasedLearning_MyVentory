# Menyalin tes Flutter ke Mobile/. Jalankan dari root proyek MyVentory.
$ErrorActionPreference = "Stop"
$src = "testing/unit/mobile/flutter"
if (-not (Test-Path "Mobile")) { throw "Folder Mobile/ tidak ditemukan. Jalankan dari root proyek." }
New-Item -ItemType Directory -Force Mobile/test, Mobile/integration_test | Out-Null
Get-ChildItem "$src/test/*.dart" | ForEach-Object { if (-not (Test-Path "Mobile/test/$($_.Name)")) { Copy-Item $_ "Mobile/test/" } }
Get-ChildItem "$src/integration_test/*.dart" | ForEach-Object { if (-not (Test-Path "Mobile/integration_test/$($_.Name)")) { Copy-Item $_ "Mobile/integration_test/" } }
if (-not (Select-String -Path Mobile/pubspec.yaml -Pattern "integration_test" -Quiet)) {
  Write-Host "PERHATIAN: tambahkan pada dev_dependencies di Mobile/pubspec.yaml:"
  Write-Host "  integration_test:"
  Write-Host "    sdk: flutter"
}
Write-Host "Selesai. Jalankan: cd Mobile; flutter test"
