#!/usr/bin/env bash
# The Arch half of sweetpotatos-update must stop when a pending library
# package drops a soname the installed desktop still loads.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
UPD="${ROOT}/packaging/sweetpotatos/sweetpotatos-update"
PASS=0
FAIL=0

assert() {
  local cond="$1" label="$2"
  if eval "${cond}"; then
    echo "[PASS] ${label}"
    PASS=$((PASS + 1))
  else
    echo "[FAIL] ${label}"
    FAIL=$((FAIL + 1))
  fi
}

tmp="$(mktemp -d)"
trap 'rm -rf "${tmp}"' EXIT
mkdir -p "${tmp}/bin" "${tmp}/cache" "${tmp}/pkg-match/usr/lib" "${tmp}/pkg-drop/usr/lib"

# A real session binary, so the check reads the soname the desktop actually loads.
session_bin=/usr/bin/swirl
assert "[[ -x '${session_bin}' ]]" "installed swirl is available for the match check"
soname="$(readelf -d "${session_bin}" | sed -n 's/.*Shared library: \[\(libdisplay-info\.so\.[0-9]*\)\]/\1/p')"
assert "[[ -n '${soname}' ]]" "swirl names the display-info library it loads"
libpath="$(ldconfig -p | awk -v soname="${soname}" '$1 == soname && !found { print $NF; found=1 }')"
assert "[[ -e '${libpath}' ]]" "that display-info library is installed"

# Pending package that still ships the soname swirl loads.
printf 'keep\n' >"${tmp}/pkg-match/usr/lib/${soname}"
tar -cf "${tmp}/cache/libdisplay-info-match.pkg.tar" -C "${tmp}/pkg-match" usr

# Pending package that dropped that soname, the libdisplay-info 0.4 failure.
printf 'drop\n' >"${tmp}/pkg-drop/usr/lib/libdisplay-info.so.999"
tar -cf "${tmp}/cache/libdisplay-info-drop.pkg.tar" -C "${tmp}/pkg-drop" usr

cat >"${tmp}/bin/pacman" <<'EOF'
#!/usr/bin/env bash
printf '%s\n' "$*" >>"${PACMAN_LOG}"
case "$*" in
  *"-Sy"*) exit 0 ;;
  *"-Sup"*)
    if [[ -s "${PACMAN_PENDING}" ]]; then
      cat "${PACMAN_PENDING}"
    fi
    exit 0
    ;;
  *"-Qo"*)
    /usr/bin/pacman -Qo "${@: -1}"
    exit $?
    ;;
  *"-Sp"*)
    printf '%s\n' "${PACMAN_PKGFILE}"
    exit 0
    ;;
  *"-Sw"*)
    exit 0
    ;;
  *"-Syu"*)
    echo "pacman -Syu must not run during the match check" >&2
    exit 1
    ;;
esac
echo "unexpected pacman: $*" >&2
exit 1
EOF
chmod 755 "${tmp}/bin/pacman"

export PATH="${tmp}/bin:${PATH}"
export PACMAN_LOG="${tmp}/pacman.log"
export PACMAN_PENDING="${tmp}/pending"
export SWEETPOTATOS_UPDATE_MATCH_ONLY=1
export SWEETPOTATOS_UPDATE_SESSION_BINS="${session_bin}"
export SWEETPOTATOS_PACMAN_CACHE="${tmp}/cache"

: >"${PACMAN_LOG}"
: >"${PACMAN_PENDING}"
assert "bash '${UPD}' >'${tmp}/none.out' 2>'${tmp}/none.err'" \
  "no pending Arch package leaves the match check clear"
assert "! grep -q -- '-Syu' '${PACMAN_LOG}'" "the match check does not install Arch packages"

printf '%s\n' libdisplay-info >"${PACMAN_PENDING}"
export PACMAN_PKGFILE=libdisplay-info-match.pkg.tar
: >"${PACMAN_LOG}"
assert "bash '${UPD}' >'${tmp}/match.out' 2>'${tmp}/match.err'" \
  "a pending library that still provides the soname matches"
assert "grep -q -- '-Sp' '${PACMAN_LOG}'" "the matching package is read before the Arch upgrade"

export PACMAN_PKGFILE=libdisplay-info-drop.pkg.tar
: >"${PACMAN_LOG}"
assert "! bash '${UPD}' >'${tmp}/drop.out' 2>'${tmp}/drop.err'" \
  "a pending library that drops the soname is held"
assert "grep -q 'Holding the Arch update' '${tmp}/drop.err'" \
  "the hold names the Arch update"
assert "grep -q '${soname}' '${tmp}/drop.err'" \
  "the hold names the library the desktop still needs"
assert "grep -q 'libdisplay-info' '${tmp}/drop.err'" \
  "the hold names the pending package"
assert "! grep -q -- '-Syu' '${PACMAN_LOG}'" "a held match check does not run pacman -Syu"

echo
echo "update/arch-match: ${PASS} passed, ${FAIL} failed"
[[ "${FAIL}" -eq 0 ]]
