#!/usr/bin/env bash
# SweetPotato app launcher — .desktop apps only (not full $PATH)
# Compact centered capsule: search + classic one-liner apps wrapped on 3 rows.
set -euo pipefail

# ~half the output wide, roomier on ultrawide, still inset (not a full strip).
CAPSULE_MIN=480
CAPSULE_MAX=960
LIST_LINES=3
ROW_HEIGHT=38
# Keep the capsule above the potato bar.
CLEARANCE=14

output_size() {
  # Sets OUT_W OUT_H from the focused (else active) output.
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

bar_geometry() {
  # Sets BAR_HEIGHT and BAR_GAP (bottom/side inset of the floating potato bar).
  BAR_HEIGHT=28
  BAR_GAP=0
  if ! command -v swirlmenu >/dev/null 2>&1; then
    return
  fi
  if ! command -v swaymsg >/dev/null 2>&1 || ! command -v jq >/dev/null 2>&1; then
    return
  fi
  local bar_json bh gap
  bar_json="$(swaymsg -t get_bar_config potato 2>/dev/null || true)"
  [[ -n "${bar_json}" ]] || return
  bh="$(jq -r '.bar_height // 0' <<<"${bar_json}" 2>/dev/null || echo 0)"
  if [[ "${bh}" =~ ^[1-9][0-9]*$ ]]; then
    BAR_HEIGHT="${bh}"
  fi
  gap="$(jq -r '.gaps.top // 0' <<<"${bar_json}" 2>/dev/null || echo 0)"
  if [[ "${gap}" =~ ^[0-9]+$ ]]; then
    BAR_GAP="${gap}"
  fi
}

capsule_args() {
  local panel side bottom capsule_h ideal min_bottom
  output_size
  panel=$(( OUT_W * 50 / 100 ))
  if (( panel < CAPSULE_MIN )); then
    panel=${CAPSULE_MIN}
  elif (( panel > CAPSULE_MAX )); then
    panel=${CAPSULE_MAX}
  fi
  side=$(( (OUT_W - panel) / 2 ))
  if (( side < 24 )); then
    side=24
  fi
  bar_geometry
  # Input row + LIST_LINES results.
  capsule_h=$(( ROW_HEIGHT * (1 + LIST_LINES) ))
  # Sit low (~15% up from the bottom edge), still clear of the bar.
  ideal=$(( OUT_H * 15 / 100 - capsule_h / 2 ))
  if (( ideal < 0 )); then
    ideal=0
  fi
  min_bottom=$(( BAR_GAP + BAR_HEIGHT + CLEARANCE ))
  if (( ideal < min_bottom )); then
    bottom=${min_bottom}
  else
    bottom=${ideal}
  fi
  # -l vertical list; -H row height; -g places the centered capsule.
  # Flags after swirlmenu defaults override -H/-g (getopt last-wins).
  printf '%s\n' -l "${LIST_LINES}" -H "${ROW_HEIGHT}" -g "0,${side},${bottom},${side}"
}

if command -v swirlmenu >/dev/null 2>&1; then
  mapfile -t CAPSULE < <(capsule_args)
  DMENU="swirlmenu ${CAPSULE[*]}"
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
  DMENU="wmenu -i -b -f \"Noto Sans 11\" -N ${SPO_SURFACE}ff -n ${SPO_TEXT}ff -M ${SPO_ACCENT}ff -m ${SPO_ON_ACCENT}ff -S ${SPO_HIGHLIGHT}ff -s ${SPO_ON_HIGHLIGHT}ff ${CAPSULE[*]}"
fi

mkdir -p "${HOME}/.cache"

exec j4-dmenu-desktop \
  --dmenu="${DMENU}" \
  --term="foot" \
  --no-generic \
  --usage-log="${HOME}/.cache/sweetpotato-apps.log"
