#!/usr/bin/env bash
# Login no longer auto-opens Hub. tips.sh exits immediately.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SP="${SWEETPOTATO_DIR:-$(cd "${ROOT}/../SweetPotato" && pwd)}"
TIPS="${SP}/swirl/scripts/tips.sh"
CHEAT="${SP}/swirl/scripts/cheatsheet.sh"
SHEET="${SP}/swirl/cheatsheet.txt"

fail() { echo "FAIL: $*" >&2; exit 1; }

tmp="$(mktemp -d)"
trap 'rm -rf "${tmp}"' EXIT

mkdir -p "${tmp}/home/.config/sweetpotatos" "${tmp}/home/.config/swirl/scripts" "${tmp}/run" "${tmp}/bin"
cp "${SHEET}" "${tmp}/home/.config/swirl/cheatsheet.txt"
printf 'print("settings-ok")\n' >"${tmp}/home/.config/swirl/scripts/settings.py"

cat >"${tmp}/bin/python3" <<'EOF'
#!/bin/bash
printf '%s\n' "$*" >>"${LAUNCH_LOG}"
exit 0
EOF
chmod 755 "${tmp}/bin/python3"

export HOME="${tmp}/home"
export XDG_CONFIG_HOME="${HOME}/.config"
export XDG_RUNTIME_DIR="${tmp}/run"
export LAUNCH_LOG="${tmp}/launched"
export PATH="${tmp}/bin:${PATH}"
export SPO_RENDER_ONLY=1

rm -f "${LAUNCH_LOG}"
timeout 2 bash "${TIPS}" || fail "tips.sh should exit 0"
[[ ! -f "${LAUNCH_LOG}" ]] || fail "tips.sh still launched Settings"

render() {
  local out
  out="$(bash "${CHEAT}" | sed $'s/\033\\[[0-9;]*m//g')"
  printf '%s' "${out}"
}

sheet="$(render)"
grep -q 'Mod+?' <<<"${sheet}" || fail "sheet lost the Mod+? line"
grep -q 'Mod+,' <<<"${sheet}" || fail "sheet lost Mod+, Settings"

echo "login tip ok"
