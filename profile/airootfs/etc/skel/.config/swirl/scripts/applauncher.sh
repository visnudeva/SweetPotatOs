#!/usr/bin/env bash
# SweetPotato app launcher — .desktop apps with descriptions.
# Screen-centered capsule: search + 6 vertical rows (one app per line).
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# Wide enough for name + full description; still a centered capsule.
CAPSULE_MIN=520
CAPSULE_MAX=1100
LIST_LINES=6
ROW_HEIGHT=30

output_size() {
  OUT_W=1920
  OUT_H=1080
  if ! command -v swaymsg >/dev/null 2>&1 || ! command -v jq >/dev/null 2>&1; then
    return
  fi
  local json w h
  json="$(swaymsg -t get_outputs 2>/dev/null | jq -r '
    (map(select(.focused == true))[0] // map(select(.active == true))[0] // .[0])
    | [
        (.current_mode.width // .rect.width // 1920),
        (.current_mode.height // .rect.height // 1080)
      ]
    | @tsv
  ' 2>/dev/null || true)"
  w="${json%%$'\t'*}"
  h="${json#*$'\t'}"
  if [[ "${w}" =~ ^[1-9][0-9]*$ ]]; then
    OUT_W="${w}"
  fi
  if [[ "${h}" =~ ^[1-9][0-9]*$ ]]; then
    OUT_H="${h}"
  fi
}

capsule_args() {
  local panel side top capsule_h
  output_size
  panel=$(( OUT_W * 58 / 100 ))
  if (( panel < CAPSULE_MIN )); then
    panel=${CAPSULE_MIN}
  elif (( panel > CAPSULE_MAX )); then
    panel=${CAPSULE_MAX}
  fi
  side=$(( (OUT_W - panel) / 2 ))
  if (( side < 24 )); then
    side=24
  fi
  capsule_h=$(( ROW_HEIGHT * (1 + LIST_LINES) ))
  top=$(( (OUT_H - capsule_h) / 2 ))
  if (( top < 0 )); then
    top=0
  fi
  # Top-anchored with equal vertical inset → screen center. --top skips -b.
  printf '%s\n' -l "${LIST_LINES}" -H "${ROW_HEIGHT}" -g "${top},${side},0,${side}"
}

if command -v swirlmenu >/dev/null 2>&1; then
  mapfile -t CAPSULE < <(capsule_args)
  export SPO_APP_DMENU="swirlmenu --top ${CAPSULE[*]}"
else
  ACTIVE="${HOME}/.config/sweetpotatos/active.sh"
  if [[ -f "${ACTIVE}" ]]; then
    # shellcheck disable=SC1090
    source "${ACTIVE}"
  fi
  : "${SPO_SURFACE:=1d1f21}"
  : "${SPO_TEXT:=f5e6e8}"
  : "${SPO_ACCENT:=a73b50}"
  : "${SPO_ON_ACCENT:=ffffff}"
  : "${SPO_HIGHLIGHT:=f79b29}"
  : "${SPO_ON_HIGHLIGHT:=1d1f21}"
  mapfile -t CAPSULE < <(capsule_args)
  export SPO_APP_DMENU="wmenu -i -f \"Noto Sans 11\" -N ${SPO_SURFACE}ff -n ${SPO_TEXT}ff -M ${SPO_ACCENT}ff -m ${SPO_ON_ACCENT}ff -S ${SPO_HIGHLIGHT}ff -s ${SPO_ON_HIGHLIGHT}ff ${CAPSULE[*]}"
fi

exec python3 "${SCRIPT_DIR}/appmenu.py"
