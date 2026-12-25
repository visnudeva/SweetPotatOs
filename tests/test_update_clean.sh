#!/usr/bin/env bash
# Interactive sweetpotatos-update cleanup must list leftovers and wait for y/N.
# Unattended runs must not remove orphans or caches.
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
mkdir -p "${tmp}/bin" "${tmp}/yay-cache/pkg"
# Make the fake AUR cache large enough that the cleaner offers it.
dd if=/dev/zero of="${tmp}/yay-cache/pkg/blob" bs=1024 count=1100 status=none

cat >"${tmp}/bin/pacman" <<'EOF'
#!/usr/bin/env bash
printf '%s\n' "$*" >>"${PACMAN_LOG}"
case "$*" in
  *"-Qdtq"*)
    if [[ -s "${PACMAN_ORPHANS}" ]]; then
      cat "${PACMAN_ORPHANS}"
    fi
    exit 0
    ;;
  *"-Qdt"*)
    if [[ -s "${PACMAN_ORPHANS}" ]]; then
      while IFS= read -r name; do
        [[ -n "${name}" ]] || continue
        printf '%s 1.0-1\n' "${name}"
      done <"${PACMAN_ORPHANS}"
    fi
    exit 0
    ;;
  *"-Rns"*)
    exit 0
    ;;
esac
echo "unexpected pacman: $*" >&2
exit 1
EOF
chmod 755 "${tmp}/bin/pacman"

cat >"${tmp}/bin/paccache" <<'EOF'
#!/usr/bin/env bash
printf '%s\n' "$*" >>"${PACCACHE_LOG}"
case "$*" in
  *"-dk3"*)
    if [[ "${PACCACHE_OLD:-0}" != 0 ]]; then
      echo "==> finished dry run: ${PACCACHE_OLD} candidates (disk space saved: 3.29 GiB)"
    else
      echo "==> finished dry run: 0 candidates (disk space saved: 0 B)"
    fi
    exit 0
    ;;
  *"-duk0"*)
    if [[ "${PACCACHE_UNUSED:-0}" != 0 ]]; then
      echo "==> finished dry run: ${PACCACHE_UNUSED} candidates (disk space saved: 121.92 MiB)"
    else
      echo "==> finished dry run: 0 candidates (disk space saved: 0 B)"
    fi
    exit 0
    ;;
  *"-rk3"*|*"-ruk0"*)
    exit 0
    ;;
esac
echo "unexpected paccache: $*" >&2
exit 1
EOF
chmod 755 "${tmp}/bin/paccache"

cat >"${tmp}/bin/flatpak" <<'EOF'
#!/usr/bin/env bash
printf '%s\n' "$*" >>"${FLATPAK_LOG}"
case "$*" in
  *"list --unused"*)
    if [[ -s "${FLATPAK_UNUSED}" ]]; then
      cat "${FLATPAK_UNUSED}"
    fi
    exit 0
    ;;
  *"uninstall --unused"*)
    exit 0
    ;;
esac
echo "unexpected flatpak: $*" >&2
exit 1
EOF
chmod 755 "${tmp}/bin/flatpak"

export PATH="${tmp}/bin:${PATH}"
export PACMAN_LOG="${tmp}/pacman.log"
export PACMAN_ORPHANS="${tmp}/orphans"
export PACCACHE_LOG="${tmp}/paccache.log"
export FLATPAK_LOG="${tmp}/flatpak.log"
export FLATPAK_UNUSED="${tmp}/flatpak-unused"
export SWEETPOTATOS_UPDATE_CLEAN_ONLY=1
export SWEETPOTATOS_YAY_CACHE="${tmp}/yay-cache"

reset_logs() {
  : >"${PACMAN_LOG}"
  : >"${PACCACHE_LOG}"
  : >"${FLATPAK_LOG}"
}

: >"${PACMAN_ORPHANS}"
: >"${FLATPAK_UNUSED}"
export PACCACHE_OLD=0
export PACCACHE_UNUSED=0
rm -rf "${SWEETPOTATOS_YAY_CACHE}"
reset_logs
export SWEETPOTATOS_UPDATE_CLEAN_ANSWERS=""
assert "bash '${UPD}' >'${tmp}/none.out' 2>'${tmp}/none.err'" \
  "a clean machine finishes the leftover check"
assert "grep -q 'Nothing leftover to clean' '${tmp}/none.out'" \
  "a clean machine says there is nothing leftover"
assert "! grep -q -- '-Rns' '${PACMAN_LOG}'" "a clean machine does not remove packages"
assert "! grep -q -- '-rk3' '${PACCACHE_LOG}'" "a clean machine does not wipe the pacman cache"

printf '%s\n' hyprutils librsync >"${PACMAN_ORPHANS}"
export PACCACHE_OLD=184
export PACCACHE_UNUSED=13
printf '%s\n' org.example.UnusedRuntime >"${FLATPAK_UNUSED}"
mkdir -p "${tmp}/yay-cache/pkg"
dd if=/dev/zero of="${tmp}/yay-cache/pkg/blob" bs=1024 count=1100 status=none
reset_logs
export SWEETPOTATOS_UPDATE_CLEAN_ANSWERS=$'n\nn\nn\nn\nn\n'
assert "bash '${UPD}' >'${tmp}/no.out' 2>'${tmp}/no.err'" \
  "answering no still finishes the leftover check"
assert "grep -q 'hyprutils' '${tmp}/no.out'" "the leftover check lists orphan packages"
assert "grep -q '3.29 GiB' '${tmp}/no.out'" "the leftover check names the old cache size"
assert "grep -q 'org.example.UnusedRuntime' '${tmp}/no.out'" \
  "the leftover check lists unused Flatpak runtimes"
assert "grep -q 'AUR build cache' '${tmp}/no.out'" "the leftover check names the AUR cache"
assert "! grep -q -- '-Rns' '${PACMAN_LOG}'" "answering no leaves orphan packages installed"
assert "! grep -q -- '-rk3' '${PACCACHE_LOG}'" "answering no leaves the old pacman cache"
assert "! grep -q -- '-ruk0' '${PACCACHE_LOG}'" "answering no leaves cache of uninstalled packages"
assert "! grep -q 'uninstall --unused' '${FLATPAK_LOG}'" "answering no leaves unused Flatpaks"
assert "[[ -d '${tmp}/yay-cache' ]]" "answering no leaves the AUR build cache"

reset_logs
export SWEETPOTATOS_UPDATE_CLEAN_ANSWERS=$'y\ny\ny\ny\ny\n'
assert "bash '${UPD}' >'${tmp}/yes.out' 2>'${tmp}/yes.err'" \
  "answering yes finishes the leftover cleanup"
assert "grep -q -- '-Rns --noconfirm hyprutils librsync' '${PACMAN_LOG}'" \
  "answering yes removes the listed orphan packages"
assert "grep -q -- '-rk3' '${PACCACHE_LOG}'" "answering yes cleans old packages from the cache"
assert "grep -q -- '-ruk0' '${PACCACHE_LOG}'" \
  "answering yes removes cache of uninstalled packages"
assert "grep -q 'uninstall --unused -y' '${FLATPAK_LOG}'" \
  "answering yes removes unused Flatpak runtimes"
assert "[[ ! -d '${tmp}/yay-cache' ]]" "answering yes clears the AUR build cache"

mkdir -p "${tmp}/yay-cache/pkg"
dd if=/dev/zero of="${tmp}/yay-cache/pkg/blob" bs=1024 count=1100 status=none
reset_logs
export SWEETPOTATOS_UPDATE_UNATTENDED=1
export SWEETPOTATOS_UPDATE_CLEAN_ANSWERS=$'y\ny\ny\ny\ny\n'
assert "bash '${UPD}' >'${tmp}/weekly.out' 2>'${tmp}/weekly.err'" \
  "an unattended run skips leftover cleanup"
assert "! grep -q 'Orphan packages' '${tmp}/weekly.out'" \
  "an unattended run does not ask about orphans"
assert "! grep -q -- '-Rns' '${PACMAN_LOG}'" "an unattended run does not remove orphans"
assert "! grep -q -- '-rk3' '${PACCACHE_LOG}'" "an unattended run does not clean the pacman cache"
assert "[[ -d '${tmp}/yay-cache' ]]" "an unattended run leaves the AUR build cache"

echo
echo "update/clean: ${PASS} passed, ${FAIL} failed"
[[ "${FAIL}" -eq 0 ]]
