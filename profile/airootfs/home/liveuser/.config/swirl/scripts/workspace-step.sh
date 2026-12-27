#!/usr/bin/env bash
# Step to the workspace above or below on this output.
#
# Swirl sorts workspaces by number. "next_on_output" from the last workspace
# creates a new one, but the new name is the lowest unused number. After an
# empty workspace is removed, that unused number can sit above the current
# workspace, so a downward step jumps back up onto the workspace that just
# disappeared. From the last workspace, open max+1 instead so the new empty
# workspace is always below.

set -euo pipefail

dir="${1:-}"
action="${2:-switch}"

if [[ "${dir}" != "next" && "${dir}" != "prev" ]]; then
  echo "usage: workspace-step.sh next|prev [switch|move]" >&2
  exit 2
fi
if [[ "${action}" != "switch" && "${action}" != "move" ]]; then
  echo "usage: workspace-step.sh next|prev [switch|move]" >&2
  exit 2
fi

command -v swaymsg >/dev/null 2>&1 || exit 0
command -v jq >/dev/null 2>&1 || exit 0

workspaces="$(swaymsg -t get_workspaces 2>/dev/null || true)"
focused_num="$(jq -r '.[] | select(.focused) | .num // empty' <<<"${workspaces}")"
max_num="$(jq -r '[.[].num // empty] | max // empty' <<<"${workspaces}")"

step_next_below() {
  local target=$((max_num + 1))
  if [[ "${action}" == "move" ]]; then
    swaymsg "move container to workspace number ${target}" >/dev/null
  else
    swaymsg "workspace number ${target}" >/dev/null
  fi
}

if [[ "${dir}" == "next" && "${focused_num}" =~ ^[0-9]+$ && "${max_num}" =~ ^[0-9]+$ && "${focused_num}" -eq "${max_num}" ]]; then
  step_next_below
  exit 0
fi

if [[ "${action}" == "move" ]]; then
  swaymsg "move container to workspace ${dir}_on_output" >/dev/null
else
  swaymsg "workspace ${dir}_on_output" >/dev/null
fi
