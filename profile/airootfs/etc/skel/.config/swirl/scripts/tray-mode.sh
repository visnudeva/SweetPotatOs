#!/usr/bin/env bash
# Keep GTK tray applets off; status.sh shows BT / mounts as text.
# Usage: tray-mode.sh [apply]
set -euo pipefail

ROOT="${SPO_CONFIG_ROOT:-${HOME}/.config}"
STATE_DIR="${ROOT}/sweetpotatos"
STATE_FILE="${STATE_DIR}/tray-mode"

running() {
  pgrep -x "$1" >/dev/null 2>&1
}

stop_bins() {
  local bin
  for bin in "$@"; do
    if running "${bin}"; then
      pkill -x "${bin}" >/dev/null 2>&1 || true
    fi
  done
}

apply() {
  mkdir -p "${STATE_DIR}"
  printf 'text\n' >"${STATE_FILE}"
  stop_bins nm-applet blueman-applet udiskie
}

# Any leftover icons/text/toggle args still mean "apply".
apply
