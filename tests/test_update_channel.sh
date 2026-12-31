#!/usr/bin/env bash
# Sanity checks for sweetpotatos-update package candidate list + helpers.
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

assert "[[ -x '${UPD}' || -f '${UPD}' ]]" "sweetpotatos-update exists"
assert "grep -q '^REPO_NAME=sweetpotatos$' '${UPD}'" "uses [sweetpotatos] repo"
assert "grep -q -- '--testing' '${UPD}'" "supports --testing"
assert "grep -q -- '--renewm' '${UPD}'" "supports --renewm lab lane"
assert "[[ -f '${ROOT}/packaging/sweetpotatos/files/usr/local/bin/sweetpotatos-renewm' ]]" \
  "sweetpotatos-renewm helper exists"
assert "! grep -qE '^[[:space:]]*renewm[[:space:]]*$' '${UPD}'" \
  "renewm is not in the default CANDIDATES desktop list"
assert "grep -q -- '--wall' '${UPD}'" "supports --wall lab lane"
assert "[[ -f '${ROOT}/packaging/sweetpotatos/files/usr/local/bin/sweetpotatos-wall' ]]" \
  "sweetpotatos-wall helper exists"
assert "! grep -qE '^[[:space:]]*wall[[:space:]]*$' '${UPD}'" \
  "wall is not in the default CANDIDATES desktop list"
assert "[[ -f '${ROOT}/packaging/wall/README.md' ]]" "wall lab README exists"
assert "grep -q -- '--stable' '${UPD}'" "supports --stable"
assert "grep -q 'pacman-repo-testing' '${UPD}'" "knows the testing release tag"
assert "grep -q 'releases/download/pacman-repo$' '${ROOT}/packaging/sweetpotatos/sweetpotatos.conf'" \
  "shipped conf defaults to the live channel"
assert "grep -q 'pacman-repo-testing' '${ROOT}/scripts/publish-repo.sh'" \
  "publish script can target the testing release"
assert "grep -q -- '--prerelease' '${ROOT}/scripts/publish-repo.sh'" \
  "testing release is marked prerelease"
assert "grep -q 'TAG=pacman-repo-testing' '${ROOT}/scripts/publish-repo.sh'" \
  "testing publish does not follow a leftover live TAG"
assert "grep -q 'sweetpotatos$' '${UPD}'" "upgrades sweetpotatos package"
assert "grep -q 'swirl$' '${UPD}'" "upgrades swirl package"
assert "grep -q 'sweetpotatos-sprout' '${UPD}'" "runs sprout after upgrade"
assert "grep -q '^  laniakea$' '${UPD}'" "testing channel can install laniakea"
assert "grep -q '^  peel$' '${UPD}'" "channel update can install peel"
assert "grep -q 'replaced by peel' '${UPD}'" "channel update removes mupdf and swayimg"
assert "grep -q \"conflicts=('mupdf' 'swayimg')\" '${ROOT}/packaging/peel/PKGBUILD'" \
  "peel package replaces mupdf and swayimg"
assert "! grep -q '^mupdf$' '${ROOT}/profile/packages.x86_64'" "ISO does not list mupdf"
assert "! grep -q '^swayimg$' '${ROOT}/profile/packages.x86_64'" "ISO does not list swayimg"
assert "grep -q '^peel$' '${ROOT}/profile/packages.x86_64'" "ISO lists peel"
assert "grep -q '^python-pillow$' '${ROOT}/profile/packages.x86_64'" "ISO lists python-pillow"
assert "grep -q '^python-numpy$' '${ROOT}/profile/packages.x86_64'" "ISO lists python-numpy"
assert "grep -q '^poppler$' '${ROOT}/profile/packages.x86_64'" "ISO lists poppler"
assert "grep -q '^djvulibre$' '${ROOT}/profile/packages.x86_64'" "ISO lists djvulibre"
assert "grep -q 'ensure_peel_defaults' '${ROOT}/packaging/sweetpotatos/sweetpotatos-sprout'" \
  "sprout sets peel as the document and picture app"
assert "grep -q 'pacman -Syu' '${UPD}'" "can run or remind Arch lane Syu"
assert "grep -q 'arch_upgrade_matches_session' '${UPD}'" \
  "Arch upgrades wait until the desktop libraries still match"
assert "grep -q 'Holding the Arch update' '${UPD}'" \
  "a library mismatch holds the Arch upgrade"
assert "grep -q 'Do you want to update those as well' '${UPD}'" \
  "prompts before Arch, AUR, and Flatpak updates"
assert "grep -q 'Remove these orphan packages' '${UPD}'" \
  "prompts before removing orphan packages"
assert "grep -q 'Remove old packages from the pacman cache' '${UPD}'" \
  "prompts before cleaning the pacman cache"
assert "grep -q 'offer_arch_clean' '${UPD}'" \
  "an interactive update offers Arch leftover cleanup"
assert "grep -q 'yay -Sua' '${UPD}'" "can upgrade AUR packages with yay"
assert "grep -q 'flatpak update' '${UPD}'" "can upgrade installed Flatpaks"
assert "grep -q 'command -v flatpak' '${UPD}'" "skips Flatpak when it is not installed"
assert "! grep -q 'swaymsg reload' '${UPD}'" "does not reload Swirl (logout required)"
assert "grep -q 'Do not Mod+Shift+c' '${UPD}'" "tells users not to reload after update"
assert "grep -q -- '--quiet apply' '${UPD}'" \
  "reapplies the saved theme after sprout"
assert "grep -q -- '--quiet apply' '${ROOT}/packaging/sweetpotatos/sweetpotatos-sprout'" \
  "sprout reapplies the saved theme"
assert "grep -q 'Open Mod+?' '${UPD}'" "tells users Mod+? is enough after update"
assert "! grep -q 'spo-upgrade' '${UPD}'" "no spo-upgrade"
assert "grep -q 'swaylock-effects' '${UPD}'" "upgrades swaylock-effects package"
assert "grep -q 'Removing swaylock' '${UPD}'" "removes stock swaylock before effects"
assert "grep -q 'Removing sway (replaced by swirl)' '${UPD}'" "removes sway before the unified swirl package"
assert "grep -q '^swaylock-effects$' '${ROOT}/profile/packages.x86_64'" "ISO lists swaylock-effects"
assert "grep -q '^clock$' '${ROOT}/profile/airootfs/etc/skel/.config/swaylock/config'" \
  "skel swaylock config enables clock"
assert "grep -q '^indicator$' '${ROOT}/profile/airootfs/etc/skel/.config/swaylock/config'" \
  "skel swaylock config enables effects indicator"
assert "grep -q 'set \\\$lockcmd swaylock' \
  '${ROOT}/profile/airootfs/etc/skel/.config/swirl/config'" \
  "skel uses explicit swaylock config path"
assert "grep -q 'getent passwd' '${UPD}'" "sprout uses getent for user home"
assert "grep -q 'Pictures/Wallpapers' '${ROOT}/packaging/sweetpotatos/sweetpotatos-sprout'" \
  "sprout syncs wallpapers into Pictures/Wallpapers"
assert "grep -q 'usr/share/sweetpotato/backgrounds' '${ROOT}/packaging/sweetpotatos/PKGBUILD'" \
  "sweetpotatos package ships system wallpapers"
assert "[[ -f '${ROOT}/profile/airootfs/etc/skel/.config/swirl/config.d/user' ]]" \
  "skel ships config.d/user"
assert "grep -q 'include ~/.config/swirl/config.d/user' \
  '${ROOT}/profile/airootfs/etc/skel/.config/swirl/config'" \
  "skel config includes user override last"

tmp="$(mktemp -d)"
trap 'rm -rf "${tmp}"' EXIT
cp "${ROOT}/packaging/sweetpotatos/sweetpotatos.conf" "${tmp}/sweetpotatos.conf"
run_apply() {
  SWEETPOTATOS_UPDATE_APPLY_ONLY=1 \
    SWEETPOTATOS_UPDATE_CONF="${tmp}/sweetpotatos.conf" \
    SWEETPOTATOS_UPDATE_CHANNEL_FILE="${tmp}/channel" \
    bash "${UPD}" "$@"
}
assert "run_apply --testing >/dev/null" "switches a copy of the conf to testing"
assert "grep -q 'download/pacman-repo-testing$' '${tmp}/sweetpotatos.conf'" \
  "testing Server URL is pacman-repo-testing"
assert "[[ \$(tr -d '[:space:]' < '${tmp}/channel') == testing ]]" "channel file records testing"
assert "run_apply >/dev/null" "plain update stays on the testing channel"
assert "grep -q 'download/pacman-repo-testing$' '${tmp}/sweetpotatos.conf'" \
  "staying on testing does not fall back to live"
assert "run_apply --stable >/dev/null" "switches back to stable"
assert "grep -q 'download/pacman-repo$' '${tmp}/sweetpotatos.conf'" \
  "stable Server URL is pacman-repo"
assert "[[ \$(tr -d '[:space:]' < '${tmp}/channel') == stable ]]" "channel file records stable"
printf '%s\n' '[sweetpotatos]' 'SigLevel = Optional TrustAll' \
  'Server = file:///tmp/SweetPotatOs/repo' >"${tmp}/sweetpotatos.conf"
assert "! run_apply --testing >/dev/null 2>&1" "refuses to rewrite a file:// Server"
assert "grep -q -- '--check' '${UPD}'" "supports --check"
assert "grep -q -- '--print-format' '${UPD}'" "check lists packages pacman would install"
assert "grep -q 'OnCalendar=Mon' '${ROOT}/packaging/sweetpotatos/sweetpotatos-update-check.timer'" \
  "weekly timer is Monday morning"
assert "grep -q 'Persistent=true' '${ROOT}/packaging/sweetpotatos/sweetpotatos-update-check.timer'" \
  "missed weekly check runs at next boot"
assert "! grep -q 'notify_sessions \"SweetPotatOs updates\"' \
  '${ROOT}/packaging/sweetpotatos/sweetpotatos-update-notify'" \
  "no desktop notice when updates are ready"
assert "grep -q '/run/archiso' '${ROOT}/packaging/sweetpotatos/sweetpotatos-update-notify'" \
  "live ISO does not notify"
assert "grep -q 'sweetpotatos-update-check.timer' '${ROOT}/packaging/sweetpotatos/sweetpotatos.install'" \
  "package enables the weekly timer"
assert "grep -q 'mkinitcpio -P' '${ROOT}/packaging/sweetpotatos/sweetpotatos.install'" \
  "upgrade rebuilds the boot image so the splash matches shutdown"
assert "grep -q \"'tumbler'\" '${ROOT}/packaging/sweetpotatos/PKGBUILD'" \
  "sweetpotatos pulls in picture previews"
assert "grep -q '^tumbler$' '${ROOT}/profile/packages.x86_64'" \
  "ISO installs tumbler for Thunar previews"
assert "grep -q 'Update (sudo sweetpotatos-update)' '${ROOT}/../SweetPotato/swirl/scripts/settings.py'" \
  "Hub Update button names sudo sweetpotatos-update"
assert "grep -q 'ExecStart=/usr/local/bin/sweetpotatos-update-notify weekly' \
  '${ROOT}/packaging/sweetpotatos/sweetpotatos-update-check.service'" \
  "weekly timer applies updates"
assert "grep -q 'SWEETPOTATOS_UPDATE_UNATTENDED' '${UPD}'" \
  "weekly run applies Arch, AUR, and Flatpak without a prompt"
assert "grep -q 'SWEETPOTATOS_UPDATE_EXTRAS_ONLY' '${UPD}'" \
  "a quiet channel does not reinstall the desktop every week"
assert "[[ -x '${ROOT}/packaging/sweetpotatos/files/usr/local/bin/sweetpotatos-auto-update' ]]" \
  "auto-update schedule helper exists"
assert "grep -q 'sweetpotatos-auto-update' '${ROOT}/packaging/sweetpotatos/PKGBUILD'" \
  "package installs the auto-update helper"
assert "grep -q 'sweetpotatos-auto-update apply' '${ROOT}/packaging/sweetpotatos/sweetpotatos.install'" \
  "package upgrade keeps the saved auto-update choice"
assert "grep -q 'Background auto updates' '${ROOT}/../SweetPotato/swirl/scripts/settings.py'" \
  "Hub Resources offers Background auto updates"
assert "grep -q 'spo-seg' '${ROOT}/../SweetPotato/swirl/scripts/spo_ui.py'" \
  "Auto updates buttons use the theme accent"
assert "grep -q 'sweetpotatos-update-notify applied' '${UPD}'" \
  "update prints what changed in the terminal"
assert "grep -q 'pacman -S --print --print-format' '${UPD}'" \
  "package preview prints names and does not install them"
assert "grep -q 'installed by plain name' '${UPD}'" \
  "Arch dependencies are not forced onto the sweetpotatos repo"
assert "grep -q 'runuser' '${ROOT}/packaging/sweetpotatos/sweetpotatos-update-notify'" \
  "root delivers the note with runuser"
assert "grep -q 'Pruning (sweetpotatos-pruning)' '${ROOT}/../SweetPotato/swirl/scripts/settings.py'" \
  "Hub Pruning button names sweetpotatos-pruning"
assert "grep -q 'Install software (Shelly)' '${ROOT}/../SweetPotato/swirl/scripts/settings.py'" \
  "Hub Install software button names Shelly"
assert "grep -q '\"Customize\"' '${ROOT}/../SweetPotato/swirl/scripts/settings.py'" \
  "Hub Resources has a Customize button"
assert "grep -q 'Changes survive updates; later binds win over defaults.' '${ROOT}/../SweetPotato/swirl/scripts/settings.py'" \
  "Customize hover explains that user binds survive updates"
assert "! grep -q '  Customize$' '${ROOT}/profile/airootfs/etc/skel/.config/swirl/cheatsheet.txt'" \
  "keybinds list no longer has a Customize section"
assert "[[ -f '${ROOT}/packaging/sweetpotatos/update-news' ]]" \
  "package ships the what-changed note"
assert "[[ \$(grep -c '^@' '${ROOT}/packaging/sweetpotatos/update-news') -ge 2 ]]" \
  "what-changed notes are kept per version"
assert "grep -q 'SWEETPOTATOS_UPDATE_FROM' '${UPD}'" \
  "update tells the note which version was installed"
assert "[[ -x '${ROOT}/packaging/sweetpotatos/files/usr/local/bin/sweetpotatos-install-nvidia' ]]" \
  "ships sweetpotatos-install-nvidia"
assert "grep -q 'sweetpotatos-install-nvidia' '${ROOT}/packaging/sweetpotatos/PKGBUILD'" \
  "PKGBUILD installs the NVIDIA helper"
assert "grep -q 'shellprocess@install-nvidia' '${ROOT}/profile/airootfs/etc/calamares/settings.conf'" \
  "Calamares runs NVIDIA install after networkcfg"
assert "grep -q '^  - notesqml$' '${ROOT}/profile/airootfs/etc/calamares/settings.conf'" \
  "Calamares shows the Notes page"
assert "grep -q 'nvidia-open' '${ROOT}/profile/airootfs/etc/calamares/branding/sweetpotatos/notesqml.qml'" \
  "Notes page mentions nvidia-open"
assert "! grep -qE '^nvidia-open$|^nvidia-utils$' '${ROOT}/profile/packages.x86_64'" \
  "ISO base does not bake in nvidia packages"

sched_tmp="$(mktemp -d)"
HELPER="${ROOT}/packaging/sweetpotatos/files/usr/local/bin/sweetpotatos-auto-update"
export SWEETPOTATOS_AUTO_UPDATE_APPLY_ONLY=1
export SWEETPOTATOS_AUTO_UPDATE_STATE="${sched_tmp}/state"
export SWEETPOTATOS_AUTO_UPDATE_DROPIN="${sched_tmp}/timer.d/schedule.conf"
export SWEETPOTATOS_AUTO_UPDATE_SYSTEMCTL_LOG="${sched_tmp}/systemctl.log"
: >"${SWEETPOTATOS_AUTO_UPDATE_SYSTEMCTL_LOG}"
bash "${HELPER}" set daily >/dev/null
assert "[[ \$(tr -d '[:space:]' < '${sched_tmp}/state') == daily ]]" "set daily records the choice"
assert "grep -q 'OnCalendar=\\*-\\*-\\* 10:00:00' '${sched_tmp}/timer.d/schedule.conf'" \
  "daily timer is every morning"
assert "[[ \$(bash '${HELPER}' get) == daily ]]" "get reports daily"
bash "${HELPER}" set off >/dev/null
assert "[[ \$(bash '${HELPER}' get) == off ]]" "set off is remembered"
assert "grep -q 'disable --now' '${sched_tmp}/systemctl.log'" "off disables the timer"
bash "${HELPER}" set weekly >/dev/null
assert "[[ \$(bash '${HELPER}' get) == weekly ]]" "set weekly is remembered"
assert "[[ ! -f '${sched_tmp}/timer.d/schedule.conf' ]]" "weekly uses the packaged Monday timer"
unset SWEETPOTATOS_AUTO_UPDATE_APPLY_ONLY SWEETPOTATOS_AUTO_UPDATE_STATE \
  SWEETPOTATOS_AUTO_UPDATE_DROPIN SWEETPOTATOS_AUTO_UPDATE_SYSTEMCTL_LOG
rm -rf "${sched_tmp}"

echo
echo "update/channel: ${PASS} passed, ${FAIL} failed"
[[ "${FAIL}" -eq 0 ]]
