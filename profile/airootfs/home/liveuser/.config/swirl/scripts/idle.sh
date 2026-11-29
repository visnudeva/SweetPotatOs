#!/usr/bin/env bash
# Apply SweetPotatOs idle policy (lock + optional suspend) via swayidle.
# Reads ~/.config/sweetpotatos/power.conf. Caffeine (runtime state) skips
# idle lock/sleep timeouts but keeps before-sleep lock + after-resume.
#
# Usage: idle.sh [apply]
# power.conf keys (seconds; 0 = never):
#   lock_sec=300
#   sleep_sec=900
set -euo pipefail

ROOT="${HOME}/.config/swirl/scripts"
POWER_CONF="${HOME}/.config/sweetpotatos/power.conf"
RUNTIME="${XDG_RUNTIME_DIR:-/tmp}"
STATEFILE="${RUNTIME}/sweetpotato-caffeine.state"
LOCKCMD="swaylock -f -C ${HOME}/.config/swaylock/config"
SUSPENDCMD="${ROOT}/suspend.sh"

DEFAULT_LOCK=300
DEFAULT_SLEEP=900

read_conf() {
  local key="$1" default="$2" val=""
  if [[ -f "${POWER_CONF}" ]]; then
    val="$(sed -n "s/^${key}=//p" "${POWER_CONF}" | head -1 | tr -d '[:space:]')"
  fi
  if [[ -z "${val}" || ! "${val}" =~ ^[0-9]+$ ]]; then
    printf '%s' "${default}"
  else
    printf '%s' "${val}"
  fi
}

ensure_conf() {
  mkdir -p "$(dirname "${POWER_CONF}")"
  if [[ ! -f "${POWER_CONF}" ]]; then
    cat >"${POWER_CONF}" <<EOF
# SweetPotatOs idle power policy (seconds; 0 = never)
lock_sec=${DEFAULT_LOCK}
sleep_sec=${DEFAULT_SLEEP}
EOF
  fi
}

caffeine_on() {
  [[ -f "${STATEFILE}" && "$(<"${STATEFILE}")" == "on" ]]
}

start_idle() {
  local lock_sec sleep_sec args
  ensure_conf
  lock_sec="$(read_conf lock_sec "${DEFAULT_LOCK}")"
  sleep_sec="$(read_conf sleep_sec "${DEFAULT_SLEEP}")"

  pkill -x swayidle 2>/dev/null || true

  args=(-w)
  if caffeine_on; then
    : # no idle timeouts while caffeine is on
  else
    if (( lock_sec > 0 )); then
      args+=(timeout "${lock_sec}" "${LOCKCMD}")
    fi
    if (( sleep_sec > 0 )); then
      # Absolute idle time from last activity (typically longer than lock).
      args+=(timeout "${sleep_sec}" "${SUSPENDCMD}")
    fi
  fi
  args+=(
    before-sleep "${LOCKCMD}"
    after-resume 'swaymsg "output * power on"'
  )

  swayidle "${args[@]}" &
  disown || true
}

cmd="${1:-apply}"
case "${cmd}" in
  apply|"")
    start_idle
    ;;
  *)
    echo "Usage: $(basename "$0") [apply]" >&2
    exit 1
    ;;
esac
