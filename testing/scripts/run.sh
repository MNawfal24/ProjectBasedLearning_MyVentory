#!/usr/bin/env bash
# Menjalankan suite pengujian MyVentory (Linux/macOS/Git Bash).
#   bash testing/scripts/run.sh api
# Suite: qa-up | qa-down | api | unit | integration | cypress | appium | e2e | report | all
set -u
SUITE="${1:-}"
TESTING="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ROOT="$(dirname "$TESTING")"
compose() { docker compose -p myventory_qa --env-file "$TESTING/.env" -f "$ROOT/docker-compose.yml" -f "$TESTING/docker-compose.qa.yml" "$@"; }
case "$SUITE" in
  qa-up)        (cd "$ROOT" && compose up -d --build); echo "Cek: curl http://localhost:8080/api/v1/health" ;;
  qa-down)      (cd "$ROOT" && compose down -v) ;;
  api)          (cd "$TESTING" && python -m pytest api) ;;
  unit)         (cd "$TESTING" && python -m pytest unit) ;;
  integration)  (cd "$TESTING" && python -m pytest integration) ;;
  appium)       (cd "$TESTING" && python -m pytest appium) ;;
  cypress)      (cd "$TESTING/web-ui/cypress" && npx cypress run) ;;
  e2e)          (cd "$TESTING/e2e" && npx playwright test) ;;
  report)       (cd "$TESTING" && python -m reporting.merge_reports) ;;
  all)          for s in unit api integration cypress appium e2e report; do bash "$0" "$s"; done ;;
  *) echo "Pemakaian: run.sh {qa-up|qa-down|api|unit|integration|cypress|appium|e2e|report|all}"; exit 1 ;;
esac
