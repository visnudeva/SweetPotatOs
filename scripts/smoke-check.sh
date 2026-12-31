#!/usr/bin/env bash
# Smoke-check SweetPotatOs profile consistency (no root required).
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ISO="${ROOT}/profile/airootfs"
FAIL=0

ok() { echo "[OK] $*"; }
bad() { echo "[FAIL] $*"; FAIL=1; }

check_file() {
  local f="$1"
  # Accept dangling enable-symlinks (unit path exists after pacstrap).
  if [[ -L "${f}" || -e "${f}" ]]; then
    ok "exists ${f#${ROOT}/}"
  else
    bad "missing ${f#${ROOT}/}"
  fi
}

check_grep() {
  local pat="$1" f="$2" label="$3"
  if [[ -f "${f}" ]] && grep -qE "${pat}" "${f}"; then
    ok "${label}"
  else
    bad "${label} (${f#${ROOT}/})"
  fi
}

check_nogrep() {
  local pat="$1" f="$2" label="$3"
  if [[ -f "${f}" ]] && grep -qE "${pat}" "${f}"; then
    bad "${label} (${f#${ROOT}/})"
  else
    ok "${label}"
  fi
}

echo "== SweetPotatOs smoke check =="

PKG_FILES="${ROOT}/packaging/sweetpotatos/files"

check_file "${ISO}/etc/skel/.local/bin/swirl"
check_file "${PKG_FILES}/usr/local/bin/swirl"
check_file "${PKG_FILES}/usr/local/bin/sweetpotatos-session"
check_file "${PKG_FILES}/usr/local/bin/sweetpotatos-displays"
check_file "${PKG_FILES}/usr/local/share/sweetpotatos/os-release"
check_file "${ISO}/etc/skel/.config/foot/foot.ini"
check_file "${ISO}/etc/skel/.config/swirl/scripts/tips.sh"
check_file "${ISO}/etc/skel/.config/swirl/scripts/cheatsheet.sh"
check_file "${ISO}/etc/skel/.config/swirl/cheatsheet.txt"
[[ -L "${ISO}/etc/systemd/system/bluetooth.service" \
  && "$(readlink "${ISO}/etc/systemd/system/bluetooth.service")" == "/dev/null" ]] \
  && ok "bluetooth.service masked by default" || bad "bluetooth.service is not masked"
[[ ! -e "${ISO}/etc/systemd/system/multi-user.target.wants/bluetooth.service" ]] \
  && ok "bluetooth.service not wanted at boot" || bad "bluetooth.service still enabled at boot"
check_file "${ISO}/etc/systemd/system/multi-user.target.wants/power-profiles-daemon.service"

check_grep '\[colors-dark\]' "${ISO}/etc/skel/.config/foot/foot.ini" "foot uses [colors-dark]"
check_grep 'alpha=1\.0' "${ISO}/etc/skel/.config/foot/foot.ini" "foot opaque alpha=1.0"
check_grep 'set \$term foot' "${ISO}/etc/skel/.config/swirl/config" "skel Mod+Return → foot"
check_grep 'shell=/usr/bin/fish' "${ISO}/etc/skel/.config/foot/foot.ini" "foot opens fish"
check_grep 'bindsym \$mod\+q kill' \
  "${ISO}/etc/skel/.config/swirl/config" "skel Mod+q closes a window"
check_nogrep 'bindsym Escape exec' \
  "${ISO}/etc/skel/.config/swirl/config" "Escape does not close a window"
check_nogrep 'escape\.sh' \
  "${ISO}/etc/skel/.config/swirl/config" "skel does not call escape.sh"
[[ ! -e "${ISO}/etc/skel/.config/swirl/scripts/escape.sh" ]] && ok "no Escape window-close script" || bad "escape.sh still present"
check_grep 'bindsym Escape mode "default"' \
  "${ISO}/etc/skel/.config/swirl/config" "resize mode still leaves on Escape"
check_grep 'Shift\+ampersand move container to workspace number 1' \
  "${ISO}/etc/skel/.config/swirl/config" "French Mod+Shift+1 moves the window"
check_grep 'application/pdf=peel.desktop' "${ISO}/etc/skel/.config/mimeapps.list" "skel opens PDFs with peel"
check_grep 'image/jpeg=peel.desktop' "${ISO}/etc/skel/.config/mimeapps.list" "skel opens pictures with peel"
[[ ! -e "${ISO}/etc/skel/.config/swayimg" ]] && ok "no leftover swayimg config" || bad "swayimg config still present"
check_nogrep '^mupdf$' "${ROOT}/profile/packages.x86_64" "ISO does not list mupdf"
check_nogrep '^swayimg$' "${ROOT}/profile/packages.x86_64" "ISO does not list swayimg"
check_grep 'set \$term foot' "${ISO}/home/liveuser/.config/swirl/config" "liveuser Mod+Return → foot"
check_grep 'sleep 10' "${ISO}/etc/skel/.config/swirl/scripts/status.sh" "status bar every 10s"
check_grep 'default_input = password' "${ISO}/etc/ly/config.ini" "Ly focuses password"
check_nogrep 'rfkill unblock bluetooth' "${ISO}/etc/skel/.config/swirl/config" "session does not unblock bluetooth"
check_grep '^swaybg_command -$' "${ISO}/etc/skel/.config/swirl/config" "swirl does not spawn an empty swaybg"
check_grep 'is-active --quiet bluetooth.service' \
  "${ISO}/etc/skel/.config/swirl/scripts/status.sh" "status bar does not start bluetoothd"
check_grep 'tips\.sh' "${ISO}/etc/skel/.config/swirl/config" "first-boot / live tips"
check_grep 'exec_always --no-startup-id /usr/local/bin/sweetpotatos-sway-xkb-watch' \
  "${ISO}/home/liveuser/.config/swirl/config" "liveuser locale1 keyboard watcher"
check_nogrep 'sweetpotatos-sway-xkb-watch' "${ISO}/etc/skel/.config/swirl/config" \
  "skel has no live Calamares xkb watcher"
check_file "${ISO}/usr/local/bin/sweetpotatos-sway-xkb-watch"
check_file "${ISO}/usr/local/bin/sweetpotatos-sway-xkb-sync"
[[ ! -e "${ISO}/usr/local/bin/spo-upgrade" ]] && ok "no spo-upgrade binary" || bad "spo-upgrade still present"
if grep -RIl 'spo-upgrade' "${ISO}" 2>/dev/null | head -n1 | grep -q .; then
  bad "spo-upgrade string still in airootfs"
else
  ok "no spo-upgrade references in airootfs"
fi
check_grep '^spore$' "${ROOT}/profile/packages.x86_64" "spore package listed"
check_grep '^peel$' "${ROOT}/profile/packages.x86_64" "peel package listed"
check_grep '^laniakea$' "${ROOT}/profile/packages.x86_64" "laniakea package listed"
check_grep '^VERSION_ID=' "${PKG_FILES}/usr/local/share/sweetpotatos/os-release" "os-release has VERSION_ID"
check_grep 'fingerprint' "${ISO}/usr/local/bin/sweetpotatos-sway-xkb-watch" \
  "xkb watcher polls locale1 via busctl"
check_nogrep '^[[:space:]]*dbus-monitor' "${ISO}/usr/local/bin/sweetpotatos-sway-xkb-watch" \
  "xkb watcher does not invoke dbus-monitor"
check_grep 'airootfs masks bluetooth.service' \
  "${ROOT}/profile/airootfs/etc/calamares/modules/services-systemd.conf" "Calamares leaves bluetooth disabled"
check_file "${PKG_FILES}/etc/systemd/zram-generator.conf"
check_grep 'zram-size = min\(ram / 2, 4096\)' \
  "${PKG_FILES}/etc/systemd/zram-generator.conf" "zram swap is half of RAM, capped"
check_grep 'compression-algorithm = lz4' \
  "${PKG_FILES}/etc/systemd/zram-generator.conf" "zram uses lz4"
check_grep '^zram-generator$' "${ROOT}/profile/packages.x86_64" "zram-generator package listed"
check_file "${PKG_FILES}/etc/polkit-1/rules.d/50-sweetpotato-bluetooth.rules"
check_grep 'systemctl", "unmask", "bluetooth.service"' \
  "${ISO}/etc/skel/.config/swirl/scripts/settings.py" "Hub can start bluetooth"
check_grep 'name: "power-profiles-daemon.service"' \
  "${ROOT}/profile/airootfs/etc/calamares/modules/services-systemd.conf" "Calamares enables power-profiles-daemon"

check_nogrep '^udiskie$' "${ROOT}/profile/packages.x86_64" "no udiskie package"
check_nogrep '^kitty$' "${ROOT}/profile/packages.x86_64" "no kitty package"
check_nogrep '^wlsunset$' "${ROOT}/profile/packages.x86_64" "no wlsunset package"
check_nogrep '^gammastep$' "${ROOT}/profile/packages.x86_64" "no gammastep package"
[[ ! -e "${ISO}/etc/skel/.config/kitty" ]] && ok "no skel kitty config" || bad "skel still has kitty config"
[[ ! -e "${ISO}/home/liveuser/.config/kitty" ]] && ok "no liveuser kitty config" || bad "liveuser still has kitty config"
[[ ! -e "${ISO}/etc/skel/.config/sway" ]] && ok "no skel sway config dir" || bad "skel still has sway config dir"

check_grep '^foot$' "${ROOT}/profile/packages.x86_64" "foot package listed"
check_grep '^btop$' "${ROOT}/profile/packages.x86_64" "btop package listed"
check_grep '^power-profiles-daemon$' "${ROOT}/profile/packages.x86_64" "power-profiles-daemon listed"
check_grep 'nwg-displays\.sh' "${ISO}/etc/skel/.config/swirl/config" "skel nwg-displays wrapper keybind"
check_grep 'sweetpotatos-displays' "${ISO}/etc/skel/.local/share/applications/nwg-displays.desktop" "skel Displays Exec uses PATH launcher"
check_grep 'nwg-displays\.sh' "${PKG_FILES}/usr/local/bin/sweetpotatos-displays" "package sweetpotatos-displays delegates to swirl wrapper"
check_grep 'GenericName=nwg-displays' "${ISO}/etc/skel/.local/share/applications/nwg-displays.desktop" "skel Displays shows nwg-displays generic name"
check_grep 'SWAYSOCK|I3SOCK' "${ISO}/etc/skel/.config/swirl/scripts/nwg-displays.sh" "nwg-displays wrapper finds IPC socket"
check_grep 'exit 0' "${ISO}/etc/skel/.config/swirl/scripts/tips.sh" "tips.sh does not auto-open Hub"
check_grep 'Mod\+\?' "${ISO}/etc/skel/.config/swirl/cheatsheet.txt" "cheatsheet lists the Mod+? keybinds page"
check_nogrep 'Live tips' "${ISO}/etc/skel/.config/swirl/scripts/tips.sh" "no multi-tip notification sequence"
check_grep 'cheatsheet\.sh' "${ISO}/etc/skel/.config/swirl/config" "Mod+? cheatsheet bind"
check_grep 'networkmanager_dmenu' "${ISO}/etc/skel/.config/swirl/config" "Wi‑Fi opens from networkmanager-dmenu"
check_nogrep 'nm-applet' "${ISO}/etc/skel/.config/swirl/config" "Wi‑Fi does not start nm-applet"
check_nogrep 'network-tray\.sh' "${ISO}/etc/skel/.config/swirl/config" "no custom Wi‑Fi tray wrapper"
check_nogrep 'click_events' "${ISO}/etc/skel/.config/swirl/scripts/status.sh" "status bar is plain text (no click protocol)"
check_nogrep 'network-applet\.py' "${ISO}/etc/skel/.config/swirl/config" "no custom network-applet"
check_grep 'SPONeonKanjiDefault.png' "${ISO}/etc/skel/.config/waypaper/config.ini" "default wallpaper SPONeonKanjiDefault"
[[ ! -e "${ISO}/etc/skel/Pictures/Wallpapers/UsefulBinds.png" ]] && ok "no UsefulBinds wallpaper" || bad "UsefulBinds still present"
[[ ! -e "${ISO}/etc/skel/Pictures/Wallpapers/BindsBG.png" ]] && ok "no BindsBG wallpaper" || bad "BindsBG still present"
[[ ! -e "${ISO}/etc/skel/Pictures/Wallpapers/NewSPODarkBG.png" ]] && ok "no NewSPODarkBG wallpaper" || bad "NewSPODarkBG still present"
[[ ! -e "${ISO}/etc/skel/Pictures/Wallpapers/NewSPOLightNoTextBG.png" ]] && ok "no NewSPOLightNoTextBG wallpaper" || bad "NewSPOLightNoTextBG still present"
check_grep 'start-kanshi\.sh' "${ISO}/etc/skel/.config/swirl/config" "skel starts kanshi from saved outputs"
check_grep 'nwg-displays\.sh' "${ISO}/etc/skel/.config/swirl/config" "skel Displays keybind"
check_nogrep 'save-display-layout\.sh' "${ISO}/etc/skel/.config/swirl/config" "no separate save-display keybind"
check_grep 'sway/workspaces' "${ISO}/etc/skel/.config/swirl/config" "skel includes sway workspaces"
check_grep '^sweetpotatos$' "${ROOT}/profile/packages.x86_64" "sweetpotatos package listed"
check_grep '^swirl$' "${ROOT}/profile/packages.x86_64" "swirl package listed"
check_grep 'set \$term foot' "${ROOT}/packaging/swirl/session/config" "default session opens foot"
check_grep 'applauncher.sh' "${ROOT}/packaging/swirl/session/config" "default session opens the app menu"
check_grep 'swirlmenu' "${ROOT}/profile/airootfs/etc/skel/.config/swirl/scripts/applauncher.sh" "app menu uses swirlmenu"
check_grep 'scroller_indicator no' "${ROOT}/packaging/swirl/session/config" "default session hides scroll marks"
check_grep 'SPONeonKanjiDefault.png' "${ROOT}/packaging/swirl/session/config" "default session wallpaper"
check_grep 'sweetpotatos-settings --toggle open controls' \
  "${ISO}/etc/skel/.config/swirl/config" "skel opens Hub Controls"
check_grep '\$mod\+Escape exec.*sweetpotatos-settings --toggle open controls' \
  "${ISO}/etc/skel/.config/swirl/config" "skel Hub Controls is Mod+Escape"
check_nogrep '\$mod\+o exec.*power-menu' \
  "${ISO}/etc/skel/.config/swirl/config" "skel has no Mod+o power menu"
check_grep 'swaybar_command swirlbar' \
  "${ISO}/etc/skel/.config/swirl/config" "skel launches swirlbar by name"
check_grep 'id potato' \
  "${ISO}/etc/skel/.config/swirl/config" "skel names the bar potato for autotile"
check_grep 'tray_padding 4' \
  "${ISO}/etc/skel/.config/swirl/config" "skel tray padding matches status icons"
check_grep 'power-menu\.sh' "${ROOT}/packaging/swirl/session/config" "default session opens the power menu"
check_grep 'power menu' "${ISO}/etc/skel/.config/swirl/cheatsheet.txt" "cheatsheet lists the power menu"
check_nogrep 'Mod\+o' \
  "${ISO}/etc/skel/.config/swirl/cheatsheet.txt" "cheatsheet has no Mod+o"
[[ -x "${ISO}/etc/skel/.config/swirl/scripts/power-menu.sh" ]] && ok "power-menu.sh is executable" || bad "power-menu.sh missing"
check_grep 'sweetpotatos-settings --toggle open controls' \
  "${ISO}/etc/skel/.config/swirl/scripts/power-menu.sh" "power-menu.sh opens Hub Controls"
check_grep 'suspend\.sh' "${ISO}/etc/skel/.config/swirl/scripts/settings.py" "Hub Sleep uses suspend.sh"
[[ -x "${ISO}/etc/skel/.config/swirl/scripts/suspend.sh" ]] && ok "suspend.sh is executable" || bad "suspend.sh missing"
check_grep 'idle\.sh' "${ISO}/etc/skel/.config/swirl/config" "skel starts idle.sh"
check_grep "after-resume 'swaymsg \"output \* power on\"'" "${ISO}/etc/skel/.config/swirl/scripts/idle.sh" "idle.sh powers the panel on after resume"
check_grep "after-resume 'swaymsg \"output \* power on\"'" "${ISO}/etc/skel/.config/swirl/scripts/caffeine.sh" "caffeine powers the panel on after resume"
check_grep 'caffeine\.sh on' "${ISO}/home/liveuser/.config/swirl/config" "liveuser starts with caffeine on"
check_nogrep '^[[:space:]]\+after-resume' \
  "${ISO}/home/liveuser/.config/swirl/config" "liveuser has no dangling swayidle after-resume"
check_grep 'smart-brightness\.sh daemon' "${ISO}/etc/skel/.config/swirl/config" "skel starts Smart Brightness"
check_grep 'smart-brightness\.sh toggle' "${ISO}/etc/skel/.config/swirl/config" "skel toggles Smart Brightness"
check_grep 'Smart Brightness' "${ISO}/etc/skel/.config/swirl/cheatsheet.txt" "cheatsheet lists Smart Brightness"
[[ -x "${ISO}/etc/skel/.config/swirl/scripts/smart-brightness.sh" ]] && ok "smart-brightness.sh is executable" || bad "smart-brightness.sh missing"
[[ -f "${ISO}/etc/skel/.config/swirl/scripts/smart-brightness-lib.py" ]] && ok "smart-brightness-lib.py present" || bad "smart-brightness-lib.py missing"
[[ -f "${ISO}/etc/skel/.config/swirl/scripts/settings.py" ]] && ok "settings.py present" || bad "settings.py missing"
check_grep 'sweetpotatos-settings' "${ISO}/etc/skel/.config/swirl/config" "skel opens Settings with Mod+,"
check_grep 'Mod\+, / Mod\+Esc' "${ISO}/etc/skel/.config/swirl/cheatsheet.txt" "cheatsheet lists Hub under Main"
check_file "${ROOT}/packaging/sweetpotatos/files/usr/local/bin/sweetpotatos-settings"
check_file "${ROOT}/packaging/sweetpotatos/files/usr/share/applications/sweetpotato-settings.desktop"
check_grep 'swaynag-power-menu.patch' "${ROOT}/packaging/swirl/PKGBUILD" "swirl builds the power-menu swirlnag patch"
check_nogrep '^sway$' "${ROOT}/profile/packages.x86_64" "ISO does not install the sway package"
check_grep '^LD_PRELOAD=$' \
  "${ISO}/etc/skel/.config/environment.d/90-sweetpotato-csd.conf" \
  "skel leaves GTK preload empty"
check_grep 'remember_open_views' \
  "${ISO}/etc/skel/.config/swirl/scripts/autotile.lua" \
  "autotile remembers windows already open"
check_grep 'lone-column-maximize.patch' \
  "${ROOT}/packaging/swirl/PKGBUILD" "swirl expands a lone column"
check_grep 'KanjiLogo.png' \
  "${ISO}/etc/skel/.config/swirl/scripts/theme.sh" \
  "fastfetch kanji logo for sweet potato and ube"
check_file "${ISO}/etc/skel/.config/swirl/scripts/SweetPotatoImo.otf"
check_file "${ISO}/etc/skel/.config/swirl/scripts/SweetPotatoImoDraw.otf"
check_file "${ISO}/etc/skel/.config/fastfetch/KanjiPink.png"
check_file "${ISO}/etc/skel/.config/fastfetch/KanjiUbe.png"
check_grep '"type": "sixel"' "${ISO}/etc/skel/.config/fastfetch/config.jsonc" \
  "fastfetch logo uses sixel (real PNG in foot, not chafa blocks)"
check_grep '"disableLinewrap": true' "${ISO}/etc/skel/.config/fastfetch/config.jsonc" \
  "fastfetch keeps long lines off the logo"
check_file "${PKG_FILES}/usr/local/share/sweetpotatos/KanjiPink.png"
check_file "${PKG_FILES}/usr/local/share/sweetpotatos/KanjiUbe.png"
check_grep '^fish$' "${ROOT}/profile/packages.x86_64" "fish shell listed for the ISO"
check_file "${ISO}/etc/skel/.config/swirl/config.d/user"
check_grep 'include ~/.config/swirl/config.d/user' \
  "${ISO}/etc/skel/.config/swirl/config" "skel loads user override last"
check_file "${ISO}/etc/skel/.config/swirl/scripts/autotile_lib.lua"
check_grep 'autotile_lib' "${ISO}/etc/skel/.config/swirl/scripts/autotile.lua" \
  "autotile loads shared lib"
check_grep 'scale_workspaces toggle' \
  "${ISO}/etc/skel/.config/swirl/config" "skel Mod+Tab toggles overview"
check_nogrep 'Shift\+Tab' \
  "${ISO}/etc/skel/.config/swirl/config" "skel has no Mod+Shift+Tab"
check_nogrep 'scale_workspace overview' \
  "${ISO}/etc/skel/.config/swirl/config" "skel has no scale_workspace overview"
check_grep 'equal-height horizontal stripes' \
  "${ROOT}/packaging/swirl/overview-coverflow-stripes.patch" \
  "overview stripes are equal height"
[[ ! -e "${ROOT}/packaging/swirl/overview-smooth-jump.patch" ]] \
  && ok "no retired overview-smooth-jump patch" \
  || bad "overview-smooth-jump patch still present"
check_grep 'Exit overview' \
  "${ROOT}/packaging/swirl/overview-click-zoom.patch" \
  "click-zoom exits overview before focus"

if [[ "${FAIL}" -ne 0 ]]; then
  echo "== FAILED =="
  exit 1
fi
echo "== PASSED =="
