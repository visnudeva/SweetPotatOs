#!/usr/bin/env bash
# Switch SweetPotato color themes and write them into the desktop configs.
# One list: sweet potato, ube, lime, dragon fruit, blueberry, monochrome.
# Every theme has a dark (charcoal) and a light (off-white) version.
# Mod+Ctrl+t opens the themer. next/toggle stay available for scripts.
# Slider hues are stored beside the theme id, follow that theme between dark
# and light, and do not recolor the other themes.
set -euo pipefail

ROOT="${SPO_CONFIG_ROOT:-${HOME}/.config}"
STATE_DIR="${ROOT}/sweetpotatos"
STATE_FILE="${STATE_DIR}/theme"
ACTIVE_FILE="${STATE_DIR}/active.sh"
HUES_FILE="${STATE_DIR}/hues"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# HSL hue of #a73b50 and #f79b29. Sliders store the same scale.
ACCENT_HUE_DEFAULT=348.33
HIGHLIGHT_HUE_DEFAULT=33.20
HUE_CUSTOM=0

THEME_IDS=(sweet-potato ube lime dragon-fruit blueberry monochrome)

QUIET=0
ARGS=()
for arg in "$@"; do
  case "${arg}" in
    --quiet) QUIET=1 ;;
    *) ARGS+=("${arg}") ;;
  esac
done
set -- "${ARGS[@]+"${ARGS[@]}"}"

usage() {
  echo "Usage: theme.sh next|prev|toggle|apply|set <id> [dark|light]|preview|presets|hue|hue-apply <id> <accent-hue> <highlight-hue> [dark|light]|hue-hex <hex> <hue>" >&2
  exit 2
}

rgb_of() {
  local h="$1"
  printf '%d;%d;%d' "0x${h:0:2}" "0x${h:2:2}" "0x${h:4:2}"
}

# shellcheck disable=SC2034
load_palette() {
  local id="$1" mode="$2"
  # Optional per-theme overrides. Empty means "use the role default" below.
  BAR_BG=
  BAR_FG=
  BAR_ACCENT=
  BAR_HIGHLIGHT=
  INK_ACCENT=
  INK_HIGHLIGHT=
  EDGE=
  MAKO_BORDER=
  # Surface and chrome shared by every theme on the same side.
  if [[ "${mode}" == light ]]; then
    SURFACE=f4f1ec; RAISED=e8e2d8; DEEP=f4f1ec; VIEW=f4f1ec
    HOVER=e0d9cf; SLIDER=cfc6ba; BORDER=d4cdc2; INACTIVE=c4bdb2
    DIM=6f675f; INACTIVE_FG=3f3a36; STRONG=
    SHADE="rgba(0,0,0,0.16)"
  else
    SURFACE=1d1f21; RAISED=222426; DEEP=181a1b; VIEW=181a1b
    HOVER=2c3032; SLIDER=3a3f42; BORDER=2e3234; INACTIVE=3a3a3a
    DIM=888888; INACTIVE_FG=aaaaaa; STRONG=ffffff
    SHADE="rgba(0,0,0,0.35)"
  fi
  case "${id}/${mode}" in
    sweet-potato/dark)
      NAME="Sweet potato"
      VIEW=151617
      TEXT=f5e6e8; MUTED=b8a8ab
      ACCENT=a73b50; HIGHLIGHT=f79b29; ON_ACCENT=ffffff; ON_HIGHLIGHT=1d1f21
      ACCENT_DIM=6e2a38; SUCCESS=c47a3a; SUCCESS_FG=1d1f21
      ADWAITA=orange
      ;;
    ube/dark)
      NAME="Ube"
      TEXT=f4f0f8; MUTED=b7a8c4
      ACCENT=9346c8; HIGHLIGHT=c9a0f5; ON_ACCENT=ffffff; ON_HIGHLIGHT=1d1f21
      ACCENT_DIM=5c3480; SUCCESS=c9a0f5; SUCCESS_FG=1d1f21
      ADWAITA=purple
      ;;
    lime/dark)
      NAME="Lime"
      TEXT=f2f6f1; MUTED=a8b5a4
      ACCENT=2bd45a; HIGHLIGHT=d2ff4a; ON_ACCENT=102414; ON_HIGHLIGHT=1d1f21
      ACCENT_DIM=178a38; SUCCESS=2bd45a; SUCCESS_FG=102414
      ADWAITA=green
      ;;
    dragon-fruit/dark)
      NAME="Dragon fruit"
      TEXT=f6f0f3; MUTED=bfa9b3
      ACCENT=da2474; HIGHLIGHT=dcced4; ON_ACCENT=ffffff; ON_HIGHLIGHT=1d1f21
      ACCENT_DIM=9e1a54; SUCCESS=da2474; SUCCESS_FG=ffffff
      ADWAITA=pink
      ;;
    blueberry/dark)
      NAME="Blueberry"
      TEXT=f0f2f8; MUTED=a7b0c6
      ACCENT=4c69cb; HIGHLIGHT=aabce3; ON_ACCENT=ffffff; ON_HIGHLIGHT=1d1f21
      ACCENT_DIM=364b92; SUCCESS=aabce3; SUCCESS_FG=1d1f21
      ADWAITA=blue
      ;;
    monochrome/dark)
      NAME="Monochrome"
      TEXT=f2f2f2; MUTED=a3a3a3
      ACCENT=f2f2f2; HIGHLIGHT=9aa0a6; ON_ACCENT=1d1f21; ON_HIGHLIGHT=1d1f21
      ACCENT_DIM=c8c8c8; SUCCESS=9aa0a6; SUCCESS_FG=1d1f21
      ADWAITA=slate
      ;;
    sweet-potato/light)
      NAME="Sweet potato"
      TEXT=241e20; MUTED=8a5a62
      ACCENT=a73b50; HIGHLIGHT=f79b29; ON_ACCENT=ffffff; ON_HIGHLIGHT=1d1f21
      ACCENT_DIM=6e2a38; SUCCESS=c47a3a; SUCCESS_FG=1d1f21
      ADWAITA=orange
      ;;
    ube/light)
      NAME="Ube"
      TEXT=211c26; MUTED=6f5d80
      ACCENT=6c2f96; HIGHLIGHT=a46ddf; ON_ACCENT=ffffff; ON_HIGHLIGHT=1d1f21
      ACCENT_DIM=512470; SUCCESS=6c2f96; SUCCESS_FG=ffffff
      ADWAITA=purple
      ;;
    lime/light)
      NAME="Lime"
      TEXT=1b221c; MUTED=566b58
      ACCENT=0f702a; HIGHLIGHT=7da407; ON_ACCENT=ffffff; ON_HIGHLIGHT=1d1f21
      ACCENT_DIM=0b531f; SUCCESS=0f702a; SUCCESS_FG=ffffff
      ADWAITA=green
      ;;
    dragon-fruit/light)
      NAME="Dragon fruit"
      TEXT=241e20; MUTED=6e6568
      ACCENT=c2256a; HIGHLIGHT=3a3336; ON_ACCENT=ffffff; ON_HIGHLIGHT=f4f1ec
      ACCENT_DIM=8e1848; SUCCESS=c2256a; SUCCESS_FG=ffffff
      ADWAITA=pink
      ;;
    blueberry/light)
      NAME="Blueberry"
      TEXT=1c1b19; MUTED=5e6570; DIM=5e6570
      ACCENT=2a3f86; HIGHLIGHT=738bbf; ON_ACCENT=ffffff; ON_HIGHLIGHT=1c1b19
      ACCENT_DIM=1e2e64; SUCCESS=2a3f86; SUCCESS_FG=ffffff
      ADWAITA=blue
      ;;
    monochrome/light)
      NAME="Monochrome"
      TEXT=1d1f21; MUTED=5e646a
      ACCENT=1d1f21; HIGHLIGHT=6e7378; ON_ACCENT=ffffff; ON_HIGHLIGHT=f4f1ec
      ACCENT_DIM=3a3f42; SUCCESS=6e7378; SUCCESS_FG=ffffff
      ADWAITA=slate
      ;;
    *)
      echo "Unknown theme: ${id}" >&2
      exit 1
      ;;
  esac
  STRONG="${STRONG:-${TEXT}}"
  BAR_BG="${BAR_BG:-${SURFACE}}"
  BAR_FG="${BAR_FG:-${STRONG}}"
  BAR_ACCENT="${BAR_ACCENT:-${ACCENT}}"
  BAR_HIGHLIGHT="${BAR_HIGHLIGHT:-${HIGHLIGHT}}"
  INK_ACCENT="${INK_ACCENT:-${ACCENT}}"
  INK_HIGHLIGHT="${INK_HIGHLIGHT:-${HIGHLIGHT}}"
  EDGE="${EDGE:-${ACCENT}}"
  MAKO_BORDER="${MAKO_BORDER:-${HIGHLIGHT}}"
  ID="${id}"
  MODE="${mode}"
  if [[ "${MODE}" == light ]]; then
    GTK_THEME=Adwaita
    ICONS=Papirus
    # Papirus and Papirus-Dark panel glyphs are light (#dfdfdf).
    # Papirus-Light draws them dark, which matches the bar text.
    TRAY_ICONS=Papirus-Light
    SCHEME=prefer-light
  else
    GTK_THEME=Adwaita-dark
    ICONS=Papirus-Dark
    TRAY_ICONS=Papirus-Dark
    SCHEME=prefer-dark
  fi
  if [[ "${MODE}" == light ]]; then
    MENUBAR="${SURFACE}"
    TUI_TITLE="${INK_ACCENT}"
    TUI_HEADER="${INK_ACCENT}"
    TUI_WARN="${INK_ACCENT}"
  else
    MENUBAR="${RAISED}"
    TUI_TITLE="${HIGHLIGHT}"
    TUI_HEADER="${SUCCESS}"
    TUI_WARN="${HIGHLIGHT}"
  fi
}

shift_hex() {
  python3 - "$1" "$2" << 'PY'
import colorsys, sys
hex_color, hue = sys.argv[1], float(sys.argv[2]) % 360
r, g, b = [int(hex_color[i:i + 2], 16) / 255 for i in (0, 2, 4)]
_h, light, sat = colorsys.rgb_to_hls(r, g, b)
r, g, b = colorsys.hls_to_rgb(hue / 360.0, light, sat)
print("".join(f"{max(0, min(255, round(c * 255))):02x}" for c in (r, g, b)))
PY
}

# Split a theme id into RESOLVED_ID and RESOLVED_MODE. RESOLVED_MODE is empty
# when the id names no side. <id>-dark and <id>-light pin a side.
resolve_id() {
  RESOLVED_MODE=
  case "$1" in
    melon) RESOLVED_ID=sweet-potato; RESOLVED_MODE=light ;;
    cyberpunk) RESOLVED_ID=sweet-potato ;;
    *-light) RESOLVED_ID="${1%-light}"; RESOLVED_MODE=light ;;
    *-dark) RESOLVED_ID="${1%-dark}"; RESOLVED_MODE=dark ;;
    *) RESOLVED_ID="$1" ;;
  esac
}

# Side for a saved theme or hues entry. Call after resolve_id. Files saved
# before mode= existed only had dragon fruit and blueberry in light.
saved_mode() {
  case "$1" in
    dark|light) printf '%s\n' "$1" ;;
    *)
      if [[ -n "${RESOLVED_MODE}" ]]; then
        printf '%s\n' "${RESOLVED_MODE}"
      elif [[ "${RESOLVED_ID}" == dragon-fruit || "${RESOLVED_ID}" == blueberry ]]; then
        printf 'light\n'
      else
        printf 'dark\n'
      fi
      ;;
  esac
}

read_hues() {
  ACCENT_HUE="${ACCENT_HUE_DEFAULT}"
  HIGHLIGHT_HUE="${HIGHLIGHT_HUE_DEFAULT}"
  HUE_ID=sweet-potato
  HUE_MODE=dark
  [[ -f "${HUES_FILE}" ]] || return 0
  local key val file_id=sweet-potato file_mode=
  while IFS='=' read -r key val; do
    case "${key}" in
      id) file_id="${val}" ;;
      mode) file_mode="${val}" ;;
      accent_hue) ACCENT_HUE="${val}" ;;
      highlight_hue) HIGHLIGHT_HUE="${val}" ;;
    esac
  done < "${HUES_FILE}"
  resolve_id "${file_id}"
  HUE_ID="${RESOLVED_ID}"
  HUE_MODE="$(saved_mode "${file_mode}")"
}

write_hues() {
  mkdir -p "${STATE_DIR}"
  printf 'id=%s\nmode=%s\naccent_hue=%s\nhighlight_hue=%s\n' \
    "${HUE_ID}" "${HUE_MODE}" "${ACCENT_HUE}" "${HIGHLIGHT_HUE}" > "${HUES_FILE}"
}

# Print the hues to use on the loaded palette, or nothing when both still
# match the preset. Hues saved on the other side carry over only where the
# slider was moved; an untouched slider takes this side's own hue.
carried_hues() {
  python3 - "$@" << 'PY'
import colorsys, sys
def hue(h):
    r, g, b = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return colorsys.rgb_to_hls(r, g, b)[0] * 360
def near(a, b):
    d = abs(float(a) - float(b)) % 360
    return min(d, 360 - d) < 0.75
accent, highlight, from_a, from_h, to_a, to_h = sys.argv[1:]
out, custom = [], False
for saved, src, dst in ((accent, from_a, to_a), (highlight, from_h, to_h)):
    if near(saved, hue(src)):
        out.append(f"{hue(dst):.2f}")
    else:
        out.append(saved)
        custom = True
if custom:
    print(" ".join(out))
PY
}

# Recolor the open theme's accent and highlight. Other themes keep the
# colors load_palette chose. Hues that still match the preset are a no-op.
apply_saved_hues() {
  HUE_CUSTOM=0
  read_hues
  [[ "${HUE_ID}" == "${ID}" ]] || return 0
  local from_accent="${ACCENT}" from_highlight="${HIGHLIGHT}" carried
  if [[ "${HUE_MODE}" != "${MODE}" ]]; then
    read -r from_accent from_highlight < <(
      load_palette "${ID}" "${HUE_MODE}"
      echo "${ACCENT} ${HIGHLIGHT}"
    )
  fi
  carried="$(carried_hues "${ACCENT_HUE}" "${HIGHLIGHT_HUE}" \
    "${from_accent}" "${from_highlight}" "${ACCENT}" "${HIGHLIGHT}")"
  [[ -n "${carried}" ]] || return 0
  read -r ACCENT_HUE HIGHLIGHT_HUE <<< "${carried}"
  ACCENT="$(shift_hex "${ACCENT}" "${ACCENT_HUE}")"
  ACCENT_DIM="$(shift_hex "${ACCENT_DIM}" "${ACCENT_HUE}")"
  HIGHLIGHT="$(shift_hex "${HIGHLIGHT}" "${HIGHLIGHT_HUE}")"
  SUCCESS="$(shift_hex "${SUCCESS}" "${HIGHLIGHT_HUE}")"
  BAR_ACCENT="${ACCENT}"
  BAR_HIGHLIGHT="${HIGHLIGHT}"
  INK_ACCENT="${ACCENT}"
  INK_HIGHLIGHT="${HIGHLIGHT}"
  EDGE="${ACCENT}"
  MAKO_BORDER="${HIGHLIGHT}"
  if [[ "${MODE}" == light ]]; then
    TUI_TITLE="${INK_ACCENT}"
    TUI_HEADER="${INK_ACCENT}"
    TUI_WARN="${INK_ACCENT}"
  else
    TUI_TITLE="${HIGHLIGHT}"
    TUI_HEADER="${SUCCESS}"
    TUI_WARN="${HIGHLIGHT}"
  fi
  HUE_CUSTOM=1
}

read_state() {
  local id=sweet-potato mode=
  if [[ -f "${STATE_FILE}" ]]; then
    # shellcheck disable=SC1090
    source "${STATE_FILE}"
  fi
  resolve_id "${id:-sweet-potato}"
  ID="${RESOLVED_ID}"
  MODE="$(saved_mode "${mode}")"
}

# Choose the theme for set / hue-apply. A bare id keeps the current side.
select_theme() {
  resolve_id "$1"
  ID="${RESOLVED_ID}"
  MODE="${RESOLVED_MODE:-${MODE}}"
  case "${2:-}" in
    "") ;;
    dark|light) MODE="$2" ;;
    *) usage ;;
  esac
}

write_state() {
  mkdir -p "${STATE_DIR}"
  cat > "${STATE_FILE}" << EOF
id=${ID}
mode=${MODE}
EOF
  local accent_rgb highlight_rgb text_rgb muted_rgb
  accent_rgb="$(rgb_of "${ACCENT}")"
  highlight_rgb="$(rgb_of "${HIGHLIGHT}")"
  text_rgb="$(rgb_of "${TEXT}")"
  muted_rgb="$(rgb_of "${MUTED}")"
  cat > "${ACTIVE_FILE}" << EOF
SPO_ID=${ID}
SPO_NAME='${NAME}'
SPO_MODE=${MODE}
SPO_SURFACE=${SURFACE}
SPO_TEXT=${TEXT}
SPO_ACCENT=${ACCENT}
SPO_HIGHLIGHT=${HIGHLIGHT}
SPO_ON_ACCENT=${ON_ACCENT}
SPO_ON_HIGHLIGHT=${ON_HIGHLIGHT}
SPO_MUTED=${MUTED}
SPO_ACCENT_RGB='${accent_rgb}'
SPO_HIGHLIGHT_RGB='${highlight_rgb}'
SPO_TEXT_RGB='${text_rgb}'
SPO_MUTED_RGB='${muted_rgb}'
SPO_GTK_THEME=${GTK_THEME}
SPO_ICONS=${ICONS}
SPO_SCHEME=${SCHEME}
SPO_ADWAITA_ACCENT=${ADWAITA}
EOF
  # Tuber and spore read this on launch. Orange title text disappears on
  # off-white, so light themes use the accent for titles and warnings.
  local tui_muted="${MUTED}"
  if [[ "${ID}/${MODE}" == sweet-potato/dark ]]; then
    tui_muted=8a5a62
  fi
  cat > "${STATE_DIR}/tui-colors" << EOF
title=#${TUI_TITLE}
text=#${TEXT}
muted=#${tui_muted}
header=#${TUI_HEADER}
ok=#${TUI_HEADER}
warn=#${TUI_WARN}
err=#${ACCENT}
sel_bg=#${HIGHLIGHT}
sel_fg=#${ON_HIGHLIGHT}
accent=#${ACCENT}
highlight=#${HIGHLIGHT}
EOF
}

replace_block() {
  local file="$1" start="$2" end="$3" tmp
  [[ -f "${file}" ]] || return 0
  tmp="$(mktemp)"
  cat > "${tmp}"
  python3 - "${file}" "${start}" "${end}" "${tmp}" << 'PY'
import pathlib, sys
path, start, end, payload_path = sys.argv[1:]
file = pathlib.Path(path)
text = file.read_text()
payload = pathlib.Path(payload_path).read_text().strip("\n")
i = text.find(start)
if i < 0:
    raise SystemExit(f"missing {start} in {path}")
j = text.find(end, i + len(start))
if j < 0:
    raise SystemExit(f"missing {end} in {path}")
# Keep the end marker's own indent. find() lands on the marker text,
# which drops leading spaces on that line.
line_start = text.rfind("\n", i, j) + 1
new = text[: i + len(start)] + "\n" + payload + "\n" + text[line_start:]
if new != text:
    file.write_text(new)
    print("changed")
PY
  rm -f "${tmp}"
}

note_change() {
  if grep -q changed; then
    CHANGED=1
  fi
}

write_configs() {
  local payload changed_note
  CHANGED=0

  payload="$(mktemp)"
  cat > "${payload}" << EOF
client.focused           #${EDGE} #${SURFACE} #${STRONG} #${ACCENT} #${EDGE}
client.focused_inactive  #${INACTIVE} #${SURFACE} #${INACTIVE_FG} #${INACTIVE} #${INACTIVE}
client.unfocused         #${INACTIVE} #${SURFACE} #${DIM} #${INACTIVE} #${INACTIVE}
client.urgent            #${HIGHLIGHT} #${HIGHLIGHT} #${ON_HIGHLIGHT} #${ACCENT} #${HIGHLIGHT}
client.placeholder       #${SURFACE} #${SURFACE} #${DIM} #${SURFACE} #${SURFACE}
client.background        #${SURFACE}
# Sticky / pinned / selection (Swirl defaults are blue — match the accent)
client.sticky            #${EDGE} #${SURFACE} #${STRONG} #${ACCENT} #${EDGE}
client.sticky_focused    #${EDGE} #${SURFACE} #${STRONG} #${ACCENT} #${EDGE}
client.pinned            #${INACTIVE} #${SURFACE} #${INACTIVE_FG} #${ACCENT} #${INACTIVE}
client.pinned_focused    #${EDGE} #${SURFACE} #${STRONG} #${ACCENT} #${EDGE}
client.selected          #${INK_HIGHLIGHT} #${SURFACE} #${STRONG} #${HIGHLIGHT} #${INK_HIGHLIGHT}
client.selected_focused  #${EDGE} #${SURFACE} #${STRONG} #${ACCENT} #${EDGE}
EOF
  local cfg
  for cfg in "${ROOT}/swirl/config"; do
    [[ -f "${cfg}" ]] || continue
    changed_note="$(replace_block "${cfg}" "# SPO-CLIENT-START" "# SPO-CLIENT-END" < "${payload}")"
    note_change <<< "${changed_note}"
    if grep -q 'icon_theme ' "${cfg}"; then
      local icon_line="    icon_theme ${TRAY_ICONS}"
      if ! grep -qx "${icon_line}" "${cfg}"; then
        sed -i "s/^[[:space:]]*icon_theme .*/${icon_line}/" "${cfg}"
        CHANGED=1
      fi
    fi
  done
  rm -f "${payload}"

  payload="$(mktemp)"
  cat > "${payload}" << EOF
        statusline #${BAR_FG}
        background #${BAR_BG}
        separator  #${BAR_ACCENT}

        # Border and fill match the bar, so each workspace is only a disc.
        # Unselected uses the highlight; the selected one uses the accent.
        focused_workspace     #${BAR_BG} #${BAR_BG} #${BAR_ACCENT}
        active_workspace      #${BAR_BG} #${BAR_BG} #${BAR_HIGHLIGHT}
        inactive_workspace    #${BAR_BG} #${BAR_BG} #${BAR_HIGHLIGHT}
        urgent_workspace      #${BAR_BG} #${BAR_BG} #${BAR_FG}
        binding_mode          #${HIGHLIGHT} #${HIGHLIGHT} #${ON_HIGHLIGHT}
EOF
  for cfg in "${ROOT}/swirl/config"; do
    [[ -f "${cfg}" ]] || continue
    changed_note="$(replace_block "${cfg}" "# SPO-BAR-START" "# SPO-BAR-END" < "${payload}")"
    note_change <<< "${changed_note}"
  done
  rm -f "${payload}"

  if [[ -f "${ROOT}/foot/foot.ini" ]]; then
    payload="$(mktemp)"
    if [[ "${ID}/${MODE}" == sweet-potato/dark && "${HUE_CUSTOM}" -eq 0 ]]; then
      cat > "${payload}" << 'EOF'
[colors-dark]
alpha=1.0
foreground=f5e6e8
background=1d1f21
regular0=1d1f21
regular1=a73b50
regular2=c47a3a
regular3=f79b29
regular4=8a5a62
regular5=c45c72
regular6=d4894a
regular7=f5e6e8
bright0=5a5a5a
bright1=c45c72
bright2=e09a5a
bright3=ffb84d
bright4=a73b50
bright5=e07088
bright6=f79b29
bright7=ffffff

selection-foreground=1d1f21
selection-background=f79b29

urls=f79b29

[colors-light]
alpha=1.0
foreground=f5e6e8
background=1d1f21
regular0=1d1f21
regular1=a73b50
regular2=c47a3a
regular3=f79b29
regular4=8a5a62
regular5=c45c72
regular6=d4894a
regular7=f5e6e8
bright0=5a5a5a
bright1=c45c72
bright2=e09a5a
bright3=ffb84d
bright4=a73b50
bright5=e07088
bright6=f79b29
bright7=ffffff

selection-foreground=1d1f21
selection-background=f79b29

urls=f79b29
EOF
    else
      cat > "${payload}" << EOF
[colors-dark]
alpha=1.0
foreground=${TEXT}
background=${SURFACE}
regular0=${SURFACE}
regular1=${INK_ACCENT}
regular2=${INK_HIGHLIGHT}
regular3=${INK_HIGHLIGHT}
regular4=${MUTED}
regular5=${INK_ACCENT}
regular6=${INK_HIGHLIGHT}
regular7=${TEXT}
bright0=${INACTIVE}
bright1=${ACCENT}
bright2=${HIGHLIGHT}
bright3=${HIGHLIGHT}
bright4=${ACCENT}
bright5=${ACCENT}
bright6=${HIGHLIGHT}
bright7=${STRONG}

selection-foreground=${ON_HIGHLIGHT}
selection-background=${HIGHLIGHT}

urls=${INK_HIGHLIGHT}

[colors-light]
alpha=1.0
foreground=${TEXT}
background=${SURFACE}
regular0=${SURFACE}
regular1=${INK_ACCENT}
regular2=${INK_HIGHLIGHT}
regular3=${INK_HIGHLIGHT}
regular4=${MUTED}
regular5=${INK_ACCENT}
regular6=${INK_HIGHLIGHT}
regular7=${TEXT}
bright0=${INACTIVE}
bright1=${ACCENT}
bright2=${HIGHLIGHT}
bright3=${HIGHLIGHT}
bright4=${ACCENT}
bright5=${ACCENT}
bright6=${HIGHLIGHT}
bright7=${STRONG}

selection-foreground=${ON_HIGHLIGHT}
selection-background=${HIGHLIGHT}

urls=${INK_HIGHLIGHT}
EOF
    fi
    changed_note="$(replace_block "${ROOT}/foot/foot.ini" "# SPO-THEME-START" "# SPO-THEME-END" < "${payload}")"
    note_change <<< "${changed_note}"
    rm -f "${payload}"
  fi

  if [[ -f "${ROOT}/mako/config" ]]; then
    changed_note="$(replace_block "${ROOT}/mako/config" "# SPO-THEME-START" "# SPO-THEME-END" << EOF
background-color=#${SURFACE}ee
text-color=#${TEXT}ff
border-color=#${MAKO_BORDER}ff
EOF
)"
    note_change <<< "${changed_note}"
    changed_note="$(replace_block "${ROOT}/mako/config" "# SPO-PROGRESS-START" "# SPO-PROGRESS-END" << EOF
progress-color=over #${ACCENT}ff
EOF
)"
    note_change <<< "${changed_note}"
    changed_note="$(replace_block "${ROOT}/mako/config" "# SPO-LOW-START" "# SPO-LOW-END" << EOF
border-color=#${INACTIVE}ff
EOF
)"
    note_change <<< "${changed_note}"
    changed_note="$(replace_block "${ROOT}/mako/config" "# SPO-NORMAL-START" "# SPO-NORMAL-END" << EOF
border-color=#${MAKO_BORDER}ff
EOF
)"
    note_change <<< "${changed_note}"
    changed_note="$(replace_block "${ROOT}/mako/config" "# SPO-CRITICAL-START" "# SPO-CRITICAL-END" << EOF
background-color=#${SURFACE}ff
border-color=#${ACCENT}ff
text-color=#${STRONG}ff
EOF
)"
    note_change <<< "${changed_note}"
  fi

  if [[ -f "${ROOT}/swaylock/config" ]]; then
    changed_note="$(replace_block "${ROOT}/swaylock/config" "# SPO-THEME-START" "# SPO-THEME-END" << EOF
color=${SURFACE}
EOF
)"
    note_change <<< "${changed_note}"
    changed_note="$(replace_block "${ROOT}/swaylock/config" "# SPO-LOCK-START" "# SPO-LOCK-END" << EOF
inside-color=${HIGHLIGHT}ff
inside-clear-color=${HIGHLIGHT}ff
inside-ver-color=${HIGHLIGHT}ff
inside-wrong-color=${HIGHLIGHT}ff
inside-caps-lock-color=${HIGHLIGHT}ff

ring-color=${ACCENT}ff
ring-clear-color=${ACCENT}ff
ring-ver-color=${ACCENT}ff
ring-wrong-color=${ACCENT}ff
ring-caps-lock-color=${ACCENT}ff

key-hl-color=${HIGHLIGHT}ff
bs-hl-color=${ACCENT}ff
caps-lock-key-hl-color=${HIGHLIGHT}ff
caps-lock-bs-hl-color=${ACCENT}ff
EOF
)"
    note_change <<< "${changed_note}"
    changed_note="$(replace_block "${ROOT}/swaylock/config" "# SPO-TEXT-START" "# SPO-TEXT-END" << EOF
text-color=${INK_ACCENT}ff
text-clear-color=${INK_ACCENT}ff
text-ver-color=${INK_ACCENT}ff
text-wrong-color=${INK_ACCENT}ff
text-caps-lock-color=${INK_ACCENT}ff

layout-bg-color=${SURFACE}cc
layout-border-color=${ACCENT}ff
layout-text-color=${STRONG}ff
EOF
)"
    note_change <<< "${changed_note}"
  fi

  if [[ -f "${ROOT}/fastfetch/config.jsonc" ]]; then
    # Sweet potato and Ube, dark and light, swap the potato mark for the
    # designed 芋 PNGs (KanjiPink / KanjiUbe). Hue sliders recolor those
    # two tones. Other presets put the potato mark back.
    local kanji=0
    if [[ "${ID}" == "sweet-potato" || "${ID}" == "ube" ]]; then
      kanji=1
    fi
    # foot speaks sixel (not kitty). chafa only paints ~cell-resolution
    # Unicode blocks, so clean PNGs still looked chunky there.
    changed_note="$(python3 - "${ROOT}/fastfetch/config.jsonc" "${INK_ACCENT}" "${INK_HIGHLIGHT}" \
      "${ACCENT}" "${HIGHLIGHT}" "${SURFACE}" "${kanji}" "${ID}" "${SCRIPT_DIR}" << 'PY'
import collections, pathlib, re, sys

path, key_color, title_color, accent, highlight, surface, kanji, theme_id, script_dir = sys.argv[1:]
file = pathlib.Path(path)
text = file.read_text()
new = re.sub(r'("keys":\s*")#[0-9A-Fa-f]+', rf'\1#{key_color}', text, count=1)
new = re.sub(r'("title":\s*")#[0-9A-Fa-f]+', rf'\1#{title_color}', new, count=1)
# First "type" in the file is logo.type.
new = re.sub(r'("type"\s*:\s*")[^"]*"', r'\1sixel"', new, count=1)
logo_dir = file.parent
kanji_png = logo_dir / "KanjiLogo.png"
script_dir = pathlib.Path(script_dir)
source_match = re.search(r'"source"\s*:\s*"([^"]*)"', new)
current_source = source_match.group(1) if source_match else ""

def set_source(body, source):
    return re.sub(r'("source"\s*:\s*")[^"]*"', rf'\1{source}"', body, count=1)

def set_logo_size(body, width, height):
    body = re.sub(r'("width"\s*:\s*)\d+', rf'\g<1>{width}', body, count=1)
    return re.sub(r'("height"\s*:\s*)\d+', rf'\g<1>{height}', body, count=1)

def potato_source():
    beside = logo_dir / "SPLogo.png"
    if beside.is_file():
        return str(beside)
    system = pathlib.Path("/usr/local/share/sweetpotatos/SPLogo.png")
    if system.is_file():
        return str(system)
    if current_source and not current_source.endswith("KanjiLogo.png"):
        return current_source
    return str(beside)

def rgb(h):
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))

def lum(c):
    r, g, b = c
    return 0.2126 * r + 0.7152 * g + 0.0722 * b

def find_asset(theme):
    name = "KanjiUbe.png" if theme == "ube" else "KanjiPink.png"
    # Prefer the synced copy beside config.jsonc, then the theme tree.
    candidates = [
        logo_dir / name,
        script_dir.parent.parent / "fastfetch" / name,
        pathlib.Path("/usr/local/share/sweetpotatos") / name,
    ]
    for c in candidates:
        if c.is_file():
            return c
    return None

def install_kanji(dest, asset, accent_hex, highlight_hex, bg_hex):
    import warnings
    from PIL import Image

    im = Image.open(asset).convert("RGBA")
    counts = collections.Counter()
    with warnings.catch_warnings():
        warnings.filterwarnings(
            "ignore",
            category=DeprecationWarning,
            message=r".*getdata is deprecated.*",
        )
        pixels = list(im.getdata())
    for r, g, b, a in pixels:
        if a < 128:
            continue
        counts[(r, g, b)] += 1
    if len(counts) < 1:
        raise RuntimeError("kanji asset has no opaque pixels")
    # Prefer two well-separated tones (AA/gradient sources list near-
    # duplicates first). Lighter → highlight, darker → accent.
    top = []
    for c, _ in counts.most_common(64):
        if all(sum((c[i] - t[i]) ** 2 for i in range(3)) > 40 * 40 for t in top):
            top.append(c)
        if len(top) >= 2:
            break
    if not top:
        raise RuntimeError("kanji asset has no opaque pixels")
    if len(top) == 1:
        hi_src = ac_src = top[0]
    else:
        a, b = top[0], top[1]
        hi_src, ac_src = (a, b) if lum(a) >= lum(b) else (b, a)

    ar, ag, ab = rgb(accent_hex)
    hr, hg, hb = rgb(highlight_hex)
    out = []
    for r, g, b, a in pixels:
        if a < 8:
            out.append((0, 0, 0, 0))
            continue
        # Soft mix by distance so AA fringes stay smooth.
        d_hi = (r - hi_src[0]) ** 2 + (g - hi_src[1]) ** 2 + (b - hi_src[2]) ** 2
        d_ac = (r - ac_src[0]) ** 2 + (g - ac_src[1]) ** 2 + (b - ac_src[2]) ** 2
        tot = d_hi + d_ac
        t = 0.5 if tot == 0 else d_ac / tot
        out.append((
            round(ar + (hr - ar) * t),
            round(ag + (hg - ag) * t),
            round(ab + (hb - ab) * t),
            a,
        ))
    im.putdata(out)

    # Supersample hard-edged source art so sixel gets soft edges at
    # terminal pixel density (not Unicode-block chafa density).
    w, h = im.size
    target = 1024
    if max(w, h) < target:
        factor = 4
        big = im.resize((w * factor, h * factor), Image.Resampling.NEAREST)
        scale = target / max(big.size)
        im = big.resize(
            (max(1, round(big.width * scale)), max(1, round(big.height * scale))),
            Image.Resampling.LANCZOS,
        )

    # Sixel alpha is on or off, so a transparent fringe chips the border.
    # Blend the edge onto the theme surface and keep those pixels opaque.
    # A fully opaque plate makes foot paint a band under the logo, so the
    # plate sits inside a transparent frame and the sixel stays transparent.
    sr, sg, sb = rgb(bg_hex)
    plate = Image.new("RGBA", im.size, (sr, sg, sb, 255))
    plate.alpha_composite(im)
    framed = Image.new("RGBA", (plate.width + 4, plate.height + 4), (0, 0, 0, 0))
    framed.paste(plate, (2, 2))
    im = framed

    dest.parent.mkdir(parents=True, exist_ok=True)
    im.save(dest, "PNG")
    return True

wrote_logo = False
if kanji == "1":
    try:
        asset = find_asset(theme_id)
        if asset is None:
            raise FileNotFoundError("KanjiPink/KanjiUbe.png")
        wrote_logo = install_kanji(kanji_png, asset, accent, highlight, surface)
        new = set_source(new, str(kanji_png))
        new = set_logo_size(new, 28, 14)
    except Exception:
        if current_source.endswith("KanjiLogo.png"):
            new = set_source(new, potato_source())
            new = set_logo_size(new, 28, 14)
elif current_source.endswith("KanjiLogo.png"):
    new = set_source(new, potato_source())
    new = set_logo_size(new, 28, 14)

if new != text or wrote_logo:
    if new != text:
        file.write_text(new)
    print("changed")
PY
)"
    note_change <<< "${changed_note}"
  fi

  if [[ -f "${ROOT}/networkmanager-dmenu/config.ini" ]]; then
    changed_note="$(python3 - "${ROOT}/networkmanager-dmenu/config.ini" \
      "${SURFACE}" "${TEXT}" "${ACCENT}" "${ON_ACCENT}" "${HIGHLIGHT}" "${ON_HIGHLIGHT}" << 'PY'
import pathlib, sys
path, surface, text, accent, on_accent, highlight, on_highlight = sys.argv[1:]
file = pathlib.Path(path)
src = file.read_text().splitlines(keepends=True)
out = []
cmd = 'dmenu_command = swirlmenu\n'
for line in src:
    if line.startswith("dmenu_command ="):
        line = cmd
    elif line.startswith("obscure_color"):
        line = f"obscure_color = #{surface}\n"
    out.append(line)
new = "".join(out)
old = "".join(src)
if new != old:
    file.write_text(new)
    print("changed")
PY
)"
    note_change <<< "${changed_note}"
  fi

  mkdir -p "${ROOT}/swirlnag"
  nag_payload="$(mktemp)"
  cat > "${nag_payload}" << EOF
font=pango:Noto Sans 10
background=${SURFACE}
text=${TEXT}
border=${ACCENT}
border-bottom=${ACCENT}
button-background=${ACCENT}
button-text=${ON_ACCENT}
details-background=${SURFACE}
message-padding=4
button-padding=2
button-border-size=1
border-bottom-size=2
button-gap=12

[warning]
background=${SURFACE}
text=${TEXT}
border=${ACCENT}
border-bottom=${ACCENT}
button-background=${ACCENT}
button-text=${ON_ACCENT}
details-background=${SURFACE}
message-padding=4
button-padding=2
button-border-size=1
border-bottom-size=2
button-gap=12
EOF
  if [[ ! -f "${ROOT}/swirlnag/config" ]] || ! cmp -s "${nag_payload}" "${ROOT}/swirlnag/config"; then
    mv -f "${nag_payload}" "${ROOT}/swirlnag/config"
    note_change <<< "changed"
  else
    rm -f "${nag_payload}"
  fi

  if [[ -f "${ROOT}/gtk-3.0/gtk.css" ]]; then
    local gtk_accent="@potato_orange"
    if [[ "${INK_HIGHLIGHT}" != "${HIGHLIGHT}" ]]; then
      gtk_accent="#${INK_HIGHLIGHT}"
    fi
    changed_note="$(replace_block "${ROOT}/gtk-3.0/gtk.css" "/* SPO-THEME-START */" "/* SPO-THEME-END */" << EOF
/* ${NAME} — ${MODE} */
@define-color potato_red #${ACCENT};
@define-color potato_orange #${HIGHLIGHT};
@define-color potato_charcoal #${SURFACE};
@define-color potato_chrome #${RAISED};
@define-color potato_panel #${DEEP};
@define-color potato_fg #${TEXT};
@define-color potato_muted #${MUTED};
@define-color potato_hover #${HOVER};
@define-color potato_slider #${SLIDER};
@define-color potato_menubar #${MENUBAR};

@define-color theme_bg_color @potato_charcoal;
@define-color theme_fg_color @potato_fg;
@define-color theme_base_color @potato_panel;
@define-color theme_text_color @potato_fg;
@define-color theme_selected_bg_color #${ACCENT};
@define-color theme_selected_fg_color #${ON_ACCENT};
@define-color accent_color ${gtk_accent};
@define-color accent_bg_color @potato_red;
@define-color accent_fg_color #${ON_ACCENT};
@define-color theme_selected_bg_color_backdrop #${ACCENT_DIM};
@define-color insensitive_bg_color @potato_chrome;
@define-color insensitive_fg_color @potato_muted;
@define-color borders_color #${BORDER};
@define-color theme_unfocused_bg_color @potato_charcoal;
@define-color theme_unfocused_fg_color @potato_muted;
@define-color theme_unfocused_base_color @potato_panel;
@define-color theme_unfocused_text_color @potato_muted;
@define-color theme_unfocused_selected_bg_color #${ACCENT_DIM};
@define-color theme_unfocused_selected_fg_color #${ON_ACCENT};
EOF
)"
    note_change <<< "${changed_note}"
  fi

  if [[ -f "${ROOT}/gtk-4.0/gtk.css" ]]; then
    changed_note="$(replace_block "${ROOT}/gtk-4.0/gtk.css" "/* SPO-THEME-START */" "/* SPO-THEME-END */" << EOF
/* ${NAME} — ${MODE} */
@define-color window_bg_color #${SURFACE};
@define-color window_fg_color #${TEXT};
@define-color view_bg_color #${VIEW};
@define-color view_fg_color #${TEXT};
@define-color headerbar_bg_color #${RAISED};
@define-color headerbar_fg_color #${TEXT};
@define-color accent_bg_color #${ACCENT};
@define-color accent_fg_color #${ON_ACCENT};
@define-color accent_color #${INK_HIGHLIGHT};
@define-color destructive_bg_color #7a2030;
@define-color destructive_fg_color #ffffff;
@define-color success_bg_color #${SUCCESS};
@define-color success_fg_color #${SUCCESS_FG};
@define-color warning_bg_color #${HIGHLIGHT};
@define-color warning_fg_color #${ON_HIGHLIGHT};
@define-color error_bg_color #${ACCENT};
@define-color error_fg_color #${ON_ACCENT};
@define-color card_bg_color #${RAISED};
@define-color card_fg_color #${TEXT};
@define-color popover_bg_color #${RAISED};
@define-color popover_fg_color #${TEXT};
@define-color shade_color ${SHADE};
@define-color sidebar_bg_color #${RAISED};
@define-color sidebar_fg_color #${TEXT};
@define-color secondary_sidebar_bg_color #${SURFACE};
@define-color secondary_sidebar_fg_color #${TEXT};
EOF
)"
    note_change <<< "${changed_note}"
  fi
}

# Step through the list and stay on the current side. ID must be known.
cycle() {
  local step=1 count="${#THEME_IDS[@]}" i
  [[ "$1" == next ]] || step=$((count - 1))
  for i in "${!THEME_IDS[@]}"; do
    if [[ "${THEME_IDS[$i]}" == "${ID}" ]]; then
      ID="${THEME_IDS[$(( (i + step) % count ))]}"
      return 0
    fi
  done
}

apply_current() {
  load_palette "${ID}" "${MODE}"
  apply_saved_hues
  write_state
  write_configs
}

list_presets() {
  local id mode
  for id in "${THEME_IDS[@]}"; do
    for mode in dark light; do
      load_palette "${id}" "${mode}"
      printf '%s\t%s\t%s\t%s\t%s\t%s\n' \
        "${ID}" "${NAME}" "${MODE}" "${SURFACE}" "${ACCENT}" "${HIGHLIGHT}"
    done
  done
}

reload_desktop() {
  if [[ -n "${SWAYSOCK:-}" ]] && command -v swaymsg >/dev/null 2>&1; then
    swaymsg reload >/dev/null 2>&1 || true
  fi
  if command -v makoctl >/dev/null 2>&1; then
    makoctl reload >/dev/null 2>&1 || true
  fi
  if [[ "${QUIET}" -eq 0 ]] && command -v notify-send >/dev/null 2>&1; then
    notify-send -a "SweetPotato" "Theme" "${NAME} (${MODE})" >/dev/null 2>&1 || true
  fi
}

preview() {
  local out="${SPO_PREVIEW:-/tmp/sweetpotato-themes.png}"
  local rows
  rows="$(list_presets)"
  python3 - "${out}" "${rows}" << 'PY'
import struct, zlib, sys
out = sys.argv[1]
themes = [line.split("\t") for line in sys.argv[2].splitlines()]
def rgb(h):
    return bytes(int(h[i:i+2], 16) for i in (0, 2, 4))
w, row_h, label_w, sw = 920, 72, 180, 140
h = row_h * len(themes)
rows = []
for _id, _name, _mode, surface, accent, highlight in themes:
    row = bytearray()
    for _y in range(row_h):
        row += b"\x00"
        for x in range(w):
            if x < label_w:
                color = surface
            elif x < label_w + sw:
                color = accent
            elif x < label_w + sw * 2:
                color = highlight
            else:
                color = surface
            row += rgb(color)
    rows.append(row)
raw = b"".join(rows)
def chunk(tag, data):
    return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
png = b"\x89PNG\r\n\x1a\n"
png += chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
png += chunk(b"IDAT", zlib.compress(raw, 9))
png += chunk(b"IEND", b"")
open(out, "wb").write(png)
print(out)
PY
}

cmd="${1:-}"
case "${cmd}" in
  preview)
    preview
    ;;
  apply)
    read_state
    apply_current
    if [[ "${CHANGED}" -eq 1 && -n "${SWAYSOCK:-}" ]]; then
      reload_desktop
    fi
    [[ "${QUIET}" -eq 1 ]] || echo "${NAME}"
    ;;
  next|prev)
    read_state
    load_palette "${ID}" "${MODE}"
    cycle "${cmd}"
    apply_current
    reload_desktop
    [[ "${QUIET}" -eq 1 ]] || echo "${NAME}"
    ;;
  toggle)
    read_state
    if [[ "${MODE}" == light ]]; then
      MODE=dark
    else
      MODE=light
    fi
    apply_current
    reload_desktop
    [[ "${QUIET}" -eq 1 ]] || echo "${NAME}"
    ;;
  set)
    [[ -n "${2:-}" ]] || usage
    read_state
    select_theme "$2" "${3:-}"
    apply_current
    reload_desktop
    [[ "${QUIET}" -eq 1 ]] || echo "${NAME}"
    ;;
  presets)
    list_presets
    ;;
  hue)
    exec python3 "${SCRIPT_DIR}/hue.py"
    ;;
  hue-hex)
    [[ -n "${2:-}" && -n "${3:-}" ]] || usage
    shift_hex "$2" "$3"
    ;;
  hue-apply)
    [[ -n "${2:-}" && -n "${3:-}" && -n "${4:-}" ]] || usage
    python3 -c 'import sys; [float(x) for x in sys.argv[1:]]' "$3" "$4" >/dev/null
    read_state
    case "$2" in
      # Older form: a bare side meant sweet potato.
      dark|light) select_theme sweet-potato "$2" ;;
      *) select_theme "$2" "${5:-}" ;;
    esac
    load_palette "${ID}" "${MODE}"
    HUE_ID="${ID}"
    HUE_MODE="${MODE}"
    ACCENT_HUE="$3"
    HIGHLIGHT_HUE="$4"
    write_hues
    apply_current
    reload_desktop
    [[ "${QUIET}" -eq 1 ]] || echo "${NAME}"
    ;;
  *)
    usage
    ;;
esac
