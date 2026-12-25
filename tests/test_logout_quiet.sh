#!/usr/bin/env bash
# Session wrapper starts swirl; bar teardown stays off the login VT.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
assert() { bash -c "$1" || { echo "FAIL: $2" >&2; exit 1; }; echo "[OK] $2"; }

WRAP="${ROOT}/packaging/sweetpotatos/files/usr/local/bin/swirl"
SKEL="${ROOT}/profile/airootfs/etc/skel/.local/bin/swirl"
LY="${ROOT}/profile/airootfs/etc/ly/config.ini"
PKGBUILD="${ROOT}/packaging/swirl/PKGBUILD"

assert "[[ -x '${WRAP}' ]]" "system swirl wrapper is executable"
grep -Fq 'exec "$bin" "$@"' "${WRAP}" || { echo "FAIL: wrapper execs the swirl binary" >&2; exit 1; }
echo "[OK] wrapper execs the swirl binary"
grep -Fq '! "$bin" -ef "$0"' "${WRAP}" || { echo "FAIL: wrapper skips itself when searching for swirl" >&2; exit 1; }
echo "[OK] wrapper skips itself when searching for swirl"
assert "grep -q 'swaybar-quiet-shutdown.patch' '${PKGBUILD}'" \
  "swirl package applies quiet bar shutdown"
# Prefer the system wrapper from ~/.local/bin.
assert "grep -q '/usr/local/bin/swirl' '${SKEL}'" "skel swirl prefers the system wrapper"
assert "grep -q '/usr/local/bin' '${LY}'" "Ly PATH finds /usr/local/bin before /usr/bin"

echo "logout quiet checks passed"
