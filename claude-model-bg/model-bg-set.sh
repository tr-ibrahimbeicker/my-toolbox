#!/bin/bash
# View or change the Claude model->background color map read by
# statusline-model-bg.sh. Config: ~/.claude/model-bg-colors.json
#
# Usage:
#   model-bg-set.sh list
#   model-bg-set.sh set <model> <RRGGBB|default>
#   model-bg-set.sh reset <model>
#
# Models: haiku sonnet opus fable. Colors are 6-digit hex (with or without a
# leading '#'); "default" (or "reset") removes the tint for that model.
#
# When you change the color of the CURRENTLY active model, this repaints the
# calling terminal immediately; otherwise the change takes effect the next time
# you switch to that model.
set -uo pipefail

CLAUDE_DIR="${CLAUDE_CONFIG_DIR:-$HOME/.claude}"
CONFIG="$CLAUDE_DIR/model-bg-colors.json"
SETTINGS="$CLAUDE_DIR/settings.json"
KNOWN="haiku sonnet opus fable"

if ! command -v jq >/dev/null 2>&1; then
  echo "Error: 'jq' is required." >&2
  exit 1
fi

ensure_config() {
  [ -f "$CONFIG" ] && return 0
  mkdir -p "$CLAUDE_DIR"
  cat > "$CONFIG" <<'JSON'
{
  "haiku": "0E2011",
  "sonnet": "default",
  "opus": "261B38",
  "fable": "332B0D"
}
JSON
}

# Normalize a color spec -> "RRGGBB" (uppercase) or "default"; empty on error.
norm_color() {
  local v="${1#\#}"
  case "$v" in
    default|reset|"") echo "default"; return 0 ;;
  esac
  if printf '%s' "$v" | grep -Eq '^[0-9A-Fa-f]{6}$'; then
    printf '%s' "$v" | tr 'a-f' 'A-F'
    return 0
  fi
  return 1
}

osc_for() {  # colorspec -> OSC string (for printf %b)
  if [ "$1" = "default" ]; then
    printf '%s' '\e]111\a'
  else
    printf '%s' "\\e]11;rgb:${1:0:2}/${1:2:2}/${1:4:2}\\a"
  fi
}

current_terminal() {
  local pid=$$ t
  while [ -n "$pid" ] && [ "$pid" -gt 1 ] 2>/dev/null; do
    t=$(ps -o tty= -p "$pid" 2>/dev/null | tr -d ' ')
    if [ -n "$t" ] && [ "$t" != "?" ] && [ "$t" != "??" ]; then
      case "$t" in /dev/*) echo "$t" ;; *) echo "/dev/$t" ;; esac
      return 0
    fi
    pid=$(ps -o ppid= -p "$pid" 2>/dev/null | tr -d ' ')
  done
  return 1
}

current_model_key() {
  local m
  m=$(jq -r '.model // ""' "$SETTINGS" 2>/dev/null)
  case "$m" in
    *haiku*) echo haiku ;; *sonnet*) echo sonnet ;;
    *opus*)  echo opus  ;; *fable*)  echo fable  ;; *) echo "" ;;
  esac
}

repaint_if_current() {  # $1 = model key just changed
  [ "$(current_model_key)" = "$1" ] || return 0
  local spec dev
  spec=$(jq -r --arg k "$1" '.[$k] // "default"' "$CONFIG")
  dev=$(current_terminal) || return 0
  [ -n "$dev" ] && { : > "$dev"; } 2>/dev/null && printf '%b' "$(osc_for "$spec")" > "$dev"
}

require_known_model() {
  if ! printf '%s' "$KNOWN" | grep -qw "$1"; then
    echo "Unknown model '$1'. Known models: $KNOWN" >&2
    exit 1
  fi
}

ensure_config
cmd="${1:-list}"

case "$cmd" in
  list)
    echo "Model background colors ($CONFIG):"
    for k in $KNOWN; do
      printf '  %-7s %s\n' "$k" "$(jq -r --arg k "$k" '.[$k] // "default"' "$CONFIG")"
    done
    ;;
  set)
    model="${2:-}"; val="${3:-}"
    require_known_model "$model"
    if ! norm=$(norm_color "$val"); then
      echo "Invalid color '$val'. Use 6-digit hex (e.g. 1A2B3C or #1A2B3C) or 'default'." >&2
      exit 1
    fi
    tmp="$(mktemp)"
    jq --arg k "$model" --arg v "$norm" '.[$k] = $v' "$CONFIG" > "$tmp" && mv "$tmp" "$CONFIG"
    echo "Set $model -> $norm"
    repaint_if_current "$model"
    ;;
  reset)
    model="${2:-}"
    require_known_model "$model"
    tmp="$(mktemp)"
    jq --arg k "$model" '.[$k] = "default"' "$CONFIG" > "$tmp" && mv "$tmp" "$CONFIG"
    echo "Reset $model -> default"
    repaint_if_current "$model"
    ;;
  *)
    echo "Usage: model-bg-set.sh [list | set <model> <hex|default> | reset <model>]" >&2
    echo "  models: $KNOWN" >&2
    exit 1
    ;;
esac
