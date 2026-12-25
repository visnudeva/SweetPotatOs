#!/usr/bin/env bash
# Run SweetPotatOs unit tests.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "${ROOT}"

FAIL=0
run() {
  local name="$1"
  shift
  echo "== ${name} =="
  if "$@"; then
    echo
  else
    echo
    FAIL=1
  fi
}

run "autotile_lib" lua "${ROOT}/tests/test_autotile_lib.lua"
run "overview" bash "${ROOT}/tests/test_overview.sh"
run "sprout" bash "${ROOT}/tests/test_sprout.sh"
run "pruning" bash "${ROOT}/tests/test_pruning.sh"
run "update_channel" bash "${ROOT}/tests/test_update_channel.sh"
run "update_arch_match" bash "${ROOT}/tests/test_update_arch_match.sh"
run "update_clean" bash "${ROOT}/tests/test_update_clean.sh"
run "update_notify" bash "${ROOT}/tests/test_update_notify.sh"
run "hues" bash "${ROOT}/tests/test_hues.sh"
run "caffeine" bash "${ROOT}/tests/test_caffeine.sh"
run "login_tip" bash "${ROOT}/tests/test_login_tip.sh"
run "smart_brightness" bash "${ROOT}/tests/test_smart_brightness.sh"
run "logout_quiet" bash "${ROOT}/tests/test_logout_quiet.sh"
run "smoke-check" bash "${ROOT}/scripts/smoke-check.sh"

if [[ "${FAIL}" -eq 0 ]]; then
  echo "ALL TESTS PASSED"
  exit 0
fi
echo "SOME TESTS FAILED"
exit 1
