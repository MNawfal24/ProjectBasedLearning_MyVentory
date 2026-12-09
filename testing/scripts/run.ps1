# Menjalankan suite pengujian MyVentory (Windows PowerShell).
#   powershell -ExecutionPolicy Bypass -File testing/scripts/run.ps1 -Suite api
# Suite: qa-up | qa-down | api | unit | integration | cypress | appium | e2e | report | all
param([Parameter(Mandatory = $true)][ValidateSet("qa-up","qa-down","api","unit","integration","cypress","appium","e2e","report","all")][string]$Suite)
$ErrorActionPreference = "Continue"
$testing = Split-Path -Parent $PSScriptRoot
$root = Split-Path -Parent $testing
$envFile = Join-Path $testing ".env"
$venvPy = Join-Path $testing ".venv\Scripts\python.exe"
$py = if (Test-Path $venvPy) { $venvPy } else { "python" }

function Compose { docker compose -p myventory_qa --env-file $envFile -f (Join-Path $root "docker-compose.yml") -f (Join-Path $testing "docker-compose.qa.yml") @args }

switch ($Suite) {
  "qa-up"   { Push-Location $root; Compose up -d --build; Pop-Location; Write-Host "Tunggu seeding selesai (sekitar 1-2 menit), cek: curl http://localhost:18080/api/v1/health" }
  "qa-down" { Push-Location $root; Compose down -v; Pop-Location }
  "api"         { Push-Location $testing; & $py -m pytest api; Pop-Location }
  "unit"        { Push-Location $testing; & $py -m pytest unit; Pop-Location }
  "integration" { Push-Location $testing; & $py -m pytest integration; Pop-Location }
  "appium"      { Push-Location $testing; & $py -m pytest appium; Pop-Location }
  "cypress"     { Push-Location (Join-Path $testing "web-ui/cypress"); npx cypress run; Pop-Location }
  "e2e"         { Push-Location (Join-Path $testing "e2e"); npx playwright test; Pop-Location }
  "report"      { Push-Location $testing; & $py -m reporting.merge_reports; Pop-Location }
  "all" {
    foreach ($s in "unit","api","integration","cypress","appium","e2e","report") { & $PSCommandPath -Suite $s }
  }
}
