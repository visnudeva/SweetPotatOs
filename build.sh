#!/usr/bin/env bash
# SweetPotatOs ISO build script — requires root.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROFILE="${ROOT}/profile"
REPO="${ROOT}/repo"
WORK="${ROOT}/work"
OUT="${ROOT}/out"
AUR_USER="${SUDO_USER:-}"

need_repo_pkg() {
  local name="$1"
  ls "${REPO}/${name}"-*.pkg.tar.* >/dev/null 2>&1
}

ensure_local_repo_pacman() {
  # Keep packages in ./repo for archiso / publish-repo.sh only.
  # Never wire [sweetpotatos] into the build host's /etc/pacman.conf — that
  # breaks Ryoku / GNOME / any non-SPO system when the sync db is missing.
  mkdir -p "${REPO}"
  if ls "${REPO}"/*.pkg.tar.* >/dev/null 2>&1; then
    repo-add -R "${REPO}/sweetpotatos.db.tar.gz" "${REPO}"/*.pkg.tar.* >/dev/null 2>&1 \
      || repo-add "${REPO}/sweetpotatos.db.tar.gz" "${REPO}"/*.pkg.tar.* >/dev/null 2>&1 || true
  fi
}

build_local_pkg() {
  local name="$1"
  local srcdir="$2"
  if [[ -z "${AUR_USER}" || "${AUR_USER}" == "root" ]]; then
    echo "Run: sudo ./build.sh (from a normal user, not root login)." >&2
    exit 1
  fi
  ensure_local_repo_pacman
  echo "[*] Building ${name} into ${REPO}..."
  pacman -S --needed --noconfirm base-devel git meson ninja 2>/dev/null || true
  local build_dir="${ROOT}/.aur-build/${name}"
  mkdir -p "${ROOT}/.aur-build"
  rm -rf "${build_dir}"
  mkdir -p "${build_dir}"
  cp -a "${srcdir}/." "${build_dir}/"
  chown -R "${AUR_USER}:${AUR_USER}" "${ROOT}/.aur-build"
  sudo -u "${AUR_USER}" bash -c "cd '${build_dir}' && makepkg -sr --noconfirm" || {
    echo "makepkg failed for ${name}; fix packaging/${name} or install the package into ${REPO}/ manually." >&2
    exit 1
  }
  cp "${build_dir}"/*.pkg.tar.* "${REPO}/"
  ensure_local_repo_pacman
  echo "[+] ${name} added to local repo."
}

build_aur_pkg() {
  local name="$1"
  local aur_url="$2"
  if [[ -z "${AUR_USER}" || "${AUR_USER}" == "root" ]]; then
    echo "Run: sudo ./build.sh --build-calamares (from a normal user, not root login)." >&2
    exit 1
  fi
  ensure_local_repo_pacman
  echo "[*] Building ${name} from AUR into ${REPO}..."
  local build_dir="${ROOT}/.aur-build/${name}"
  mkdir -p "${ROOT}/.aur-build"
  chown -R "${AUR_USER}:${AUR_USER}" "${ROOT}/.aur-build"
  pacman -S --needed --noconfirm base-devel git
  # Avoid interactive jack provider prompts when AUR deps pull in mpv/ffmpeg
  pacman -S --needed --noconfirm --asdeps pipewire-jack 2>/dev/null || true
  if [[ ! -d "${build_dir}/.git" ]]; then
    sudo -u "${AUR_USER}" git clone --depth 1 "${aur_url}" "${build_dir}"
  else
    sudo -u "${AUR_USER}" git -C "${build_dir}" pull --ff-only || true
  fi
  sudo -u "${AUR_USER}" bash -c "cd '${build_dir}' && makepkg -sr --noconfirm" || {
    echo "makepkg failed; install ${name} into ${REPO}/ manually." >&2
    exit 1
  }
  shopt -s nullglob
  local built=( "${build_dir}"/*.pkg.tar.* )
  shopt -u nullglob
  if ((${#built[@]} == 0)); then
    echo "makepkg produced no packages for ${name}" >&2
    exit 1
  fi
  cp "${built[@]}" "${REPO}/"
  ensure_local_repo_pacman
  echo "[+] ${name} added to local repo."
}

if [[ "${EUID}" -ne 0 ]]; then
  echo "This script must be run as root (sudo ./build.sh)." >&2
  exit 1
fi

if ! command -v mkarchiso >/dev/null 2>&1; then
  echo "[*] Installing archiso..."
  pacman -S --needed --noconfirm archiso
fi

mkdir -p "${REPO}" "${OUT}"

DO_CALAMARES=0
DO_SWIRL=0
DO_SWEETPOTATOS=0
DO_AUR_APPS=0
DO_LANIAKEA=0
DO_ISO=1
for arg in "$@"; do
  case "${arg}" in
    --build-calamares) DO_CALAMARES=1; DO_ISO=0 ;;
    --build-swirl) DO_SWIRL=1; DO_ISO=0 ;;
    --build-sweetpotatos) DO_SWEETPOTATOS=1; DO_ISO=0 ;;
    --build-aur-apps) DO_AUR_APPS=1; DO_ISO=0 ;;
    --build-laniakea) DO_LANIAKEA=1; DO_ISO=0 ;;
    --build-packages) DO_CALAMARES=1; DO_SWIRL=1; DO_SWEETPOTATOS=1; DO_AUR_APPS=1; DO_ISO=0 ;;
    --help|-h)
      cat <<EOF
Usage: sudo ./build.sh [options]

  (no args)           Build ISO (requires calamares + swirl + AUR apps in repo/)
  --build-calamares   Build Calamares into repo/ only
  --build-swirl       Build Swirl compositor into repo/ only
  --build-sweetpotatos  Build sweetpotatos branding package into repo/ only
  --build-laniakea    Build laniakea wallpaper app into repo/ only
  --build-aur-apps    Build yay-bin + shelly-bin + localsend-bin + spore + tuber + peel + laniakea + swaylock-effects + brave-origin-bin into repo/ only
  --build-packages    Build calamares + swirl + sweetpotatos + AUR apps into repo/ only
EOF
      exit 0
      ;;
  esac
done

# Auto-build missing packages when building the ISO
if (( DO_ISO )); then
  need_repo_pkg calamares || DO_CALAMARES=1
  need_repo_pkg swirl || DO_SWIRL=1
  need_repo_pkg sweetpotatos || DO_SWEETPOTATOS=1
  need_repo_pkg yay-bin || DO_AUR_APPS=1
  need_repo_pkg shelly-bin || DO_AUR_APPS=1
  need_repo_pkg localsend-bin || DO_AUR_APPS=1
  need_repo_pkg spore || DO_AUR_APPS=1
  need_repo_pkg tuber || DO_AUR_APPS=1
  need_repo_pkg peel || DO_AUR_APPS=1
  need_repo_pkg swaylock-effects || DO_AUR_APPS=1
  need_repo_pkg brave-origin-bin || DO_AUR_APPS=1
  need_repo_pkg python-screeninfo || DO_AUR_APPS=1
  need_repo_pkg python-imageio-ffmpeg || DO_AUR_APPS=1
  need_repo_pkg waypaper || DO_AUR_APPS=1
fi

if (( DO_CALAMARES )) && ! need_repo_pkg calamares; then
  build_local_pkg calamares "${ROOT}/packaging/calamares"
elif (( DO_CALAMARES )); then
  echo "[*] calamares already in ${REPO}/ — skipping"
fi

if (( DO_SWIRL )) && ! need_repo_pkg swirl; then
  build_local_pkg swirl "${ROOT}/packaging/swirl"
elif (( DO_SWIRL )); then
  echo "[*] swirl already in ${REPO}/ — skipping"
fi

if (( DO_SWEETPOTATOS )) && ! need_repo_pkg sweetpotatos; then
  build_local_pkg sweetpotatos "${ROOT}/packaging/sweetpotatos"
elif (( DO_SWEETPOTATOS )); then
  echo "[*] sweetpotatos already in ${REPO}/ — skipping"
fi

if (( DO_LANIAKEA )) && ! need_repo_pkg laniakea; then
  build_local_pkg laniakea "${ROOT}/packaging/laniakea"
elif (( DO_LANIAKEA )); then
  echo "[*] laniakea already in ${REPO}/ — skipping"
fi

if (( DO_AUR_APPS )); then
  need_repo_pkg yay-bin || build_aur_pkg yay-bin https://aur.archlinux.org/yay-bin.git
  # Local PKGBUILD: AUR shelly-bin often blocked/empty behind Anubis; no zig needed
  need_repo_pkg shelly-bin || build_local_pkg shelly-bin "${ROOT}/packaging/shelly-bin"
  # Local PKGBUILD: adds libayatana-indicator + ayatana-ido (Arch appindicator omits them)
  need_repo_pkg localsend-bin || build_local_pkg localsend-bin "${ROOT}/packaging/localsend-bin"
  need_repo_pkg spore || build_local_pkg spore "${ROOT}/packaging/spore"
  need_repo_pkg tuber || build_local_pkg tuber "${ROOT}/packaging/tuber"
  need_repo_pkg peel || build_local_pkg peel "${ROOT}/packaging/peel"
  need_repo_pkg laniakea || build_local_pkg laniakea "${ROOT}/packaging/laniakea"
  # Local PKGBUILD: jirutka fork with clock; replaces Arch swaylock
  need_repo_pkg swaylock-effects || build_local_pkg swaylock-effects "${ROOT}/packaging/swaylock-effects"
  # Local PKGBUILD: AUR prepare() still chmods brave/; zip ships brave-origin
  need_repo_pkg brave-origin-bin || build_local_pkg brave-origin-bin "${ROOT}/packaging/brave-origin-bin"
  # waypaper AUR deps not in official repos — build and install them first
  need_repo_pkg python-screeninfo || build_aur_pkg python-screeninfo https://aur.archlinux.org/python-screeninfo.git
  need_repo_pkg python-imageio-ffmpeg || build_aur_pkg python-imageio-ffmpeg https://aur.archlinux.org/python-imageio-ffmpeg.git
  # Install AUR deps into the build host so makepkg can resolve them for waypaper
  pacman -U --needed --noconfirm \
    "${REPO}"/python-screeninfo-*.pkg.tar.* \
    "${REPO}"/python-imageio-ffmpeg-*.pkg.tar.* 2>/dev/null || true
  need_repo_pkg waypaper || build_aur_pkg waypaper https://aur.archlinux.org/waypaper.git
fi

if ! need_repo_pkg calamares || ! need_repo_pkg swirl || ! need_repo_pkg sweetpotatos \
  || ! need_repo_pkg yay-bin || ! need_repo_pkg shelly-bin \
  || ! need_repo_pkg localsend-bin || ! need_repo_pkg spore || ! need_repo_pkg tuber \
  || ! need_repo_pkg peel \
  || ! need_repo_pkg swaylock-effects \
  || ! need_repo_pkg brave-origin-bin \
  || ! need_repo_pkg python-screeninfo || ! need_repo_pkg python-imageio-ffmpeg \
  || ! need_repo_pkg waypaper; then
  cat >&2 <<EOF
[!] Local repo is missing required packages in ${REPO}/

Build them first:

  sudo ./build.sh --build-packages   # builds calamares, swirl, sweetpotatos, yay-bin, shelly-bin, localsend-bin, spore, tuber, peel, laniakea, swaylock-effects, brave-origin-bin, waypaper

EOF
  exit 1
fi

# Always rebuild repo DB from scratch to ensure every package is indexed.
# Do NOT use repo-add -R: it tries to restore xattrs from the old DB via bsdtar,
# which fails on non-Arch filesystems (e.g. Fedora overlayfs in the container).
echo "[*] Refreshing local repo database..."
rm -f "${REPO}/sweetpotatos.db.tar.gz" "${REPO}/sweetpotatos.db" \
      "${REPO}/sweetpotatos.files.tar.gz" "${REPO}/sweetpotatos.files"
repo-add "${REPO}/sweetpotatos.db.tar.gz" "${REPO}"/*.pkg.tar.*

if (( ! DO_ISO )); then
  echo "[+] Packages ready in ${REPO}/"
  ls -la "${REPO}/"*.pkg.tar.* 2>/dev/null || true
  exit 0
fi

echo "[*] Building SweetPotatOs ISO (profile: ${PROFILE})..."
# Fresh work tree avoids leftover overlay/package file conflicts from failed builds.
# Container builds bind-mount work/; do not rmdir the mountpoint itself.
if mountpoint -q "${WORK}" 2>/dev/null; then
  find "${WORK}" -mindepth 1 -delete 2>/dev/null || true
else
  rm -rf "${WORK}"
fi
mkdir -p "${WORK}"
PACMAN_CONF="${PROFILE}/pacman.conf"
PACMAN_BACKUP="$(mktemp)"
cp "${PACMAN_CONF}" "${PACMAN_BACKUP}"
sed -i "s|^Server = file://.*|Server = file://${REPO}|" "${PACMAN_CONF}"
# Copy back in place so the file keeps its owner and mode.
restore_pacman_conf() {
  cat "${PACMAN_BACKUP}" > "${PACMAN_CONF}"
  rm -f "${PACMAN_BACKUP}"
}
trap restore_pacman_conf EXIT
mkarchiso -v -w "${WORK}" -o "${OUT}" "${PROFILE}"
restore_pacman_conf
trap - EXIT

ISO_VERSION="$(sed -n 's/^iso_version="\(.*\)"/\1/p' "${PROFILE}/profiledef.sh")"
ISO_FINAL_NAME="${SWEETPOTATOS_ISO_NAME:-Sweetpotatos_${ISO_VERSION}.iso}"
if [[ -n "${ISO_FINAL_NAME}" ]]; then
  latest_iso="$(find "${OUT}" -maxdepth 1 -name '*.iso' -type f -printf '%T@ %p\n' 2>/dev/null \
    | sort -rn | head -1 | cut -d' ' -f2-)"
  if [[ -n "${latest_iso}" && "$(basename "${latest_iso}")" != "${ISO_FINAL_NAME}" ]]; then
    echo "[*] Renaming $(basename "${latest_iso}") → ${ISO_FINAL_NAME}"
    mv -f "${latest_iso}" "${OUT}/${ISO_FINAL_NAME}"
  fi
fi

echo
echo "[+] Done. ISO(s) in: ${OUT}/"
ls -la "${OUT}/" 2>/dev/null || true
