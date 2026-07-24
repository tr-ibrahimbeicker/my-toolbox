#!/bin/bash
# Claude Code statusLine command: tint the terminal background by active model.
#
# Two jobs:
#   1. Print the status line (model name + cwd + git branch) to stdout.
#   2. Side effect: when the active model (or its configured color) changes,
#      repaint the terminal background to match it.
#
# Colors are read from ~/.claude/model-bg-colors.json (managed with the
# `/model-bg` slash command or model-bg-set.sh). Built-in defaults are used for
# any model missing from that file, or if the file is absent.
#
# Why a statusLine and not a ConfigChange hook: ConfigChange only notifies OTHER
# sessions of an external settings-file change, never the session that ran
# /model. statusLine re-runs inside the ACTIVE session on model change, so it's
# the only in-session trigger. Like hooks, it has no controlling terminal, so we
# find this session's terminal (pts on Linux, ttys on macOS) by walking up the
# process tree to the parent `claude` process and write the OSC there.
#
# Requirements: jq, a terminal emulator that supports OSC 11 (background color).
# Works in real terminals only — IDE-hosted sessions have no tty to paint.

INPUT=$(cat)

CLAUDE_DIR="${CLAUDE_CONFIG_DIR:-$HOME/.claude}"
CONFIG="$CLAUDE_DIR/model-bg-colors.json"

# --- extract fields from the statusLine JSON payload ---
MODEL_ID=$(printf '%s' "$INPUT" | jq -r '.model.id // ""' 2>/dev/null)
MODEL_NAME=$(printf '%s' "$INPUT" | jq -r '.model.display_name // .model.id // "?"' 2>/dev/null)
SESSION_ID=$(printf '%s' "$INPUT" | jq -r '.session_id // "nosession"' 2>/dev/null)
CUR_DIR=$(printf '%s' "$INPUT" | jq -r '.workspace.current_dir // .cwd // ""' 2>/dev/null)

# --- resolve model family -> config key + status-line dot color ---
case "$MODEL_ID" in
  *haiku*)  KEY=haiku;  FG=$'\e[32m' ;;  # green
  *sonnet*) KEY=sonnet; FG=$'\e[37m' ;;  # gray
  *opus*)   KEY=opus;   FG=$'\e[35m' ;;  # magenta
  *fable*)  KEY=fable;  FG=$'\e[33m' ;;  # yellow
  *)        KEY="";     FG=$'\e[36m' ;;  # cyan (unknown)
esac
RESET=$'\e[0m'

# Built-in fallback color per family ("default" = reset to terminal default).
builtin_color() {
  case "$1" in
    haiku) echo "0E2011" ;;  # dark green
    opus)  echo "261B38" ;;  # dark purple
    fable) echo "332B0D" ;;  # dark golden
    *)     echo "default" ;; # sonnet / unknown: no tint
  esac
}

# Look up the configured color (falling back to the built-in default).
COLOR="default"
if [ -n "$KEY" ]; then
  if [ -f "$CONFIG" ]; then
    COLOR=$(jq -r --arg k "$KEY" '.[$k] // empty' "$CONFIG" 2>/dev/null)
  fi
  [ -z "$COLOR" ] && COLOR=$(builtin_color "$KEY")
fi

# Build the OSC 11 background sequence from the color spec.
case "$COLOR" in
  default|reset|"") BG='\e]111\a' ;;
  *)                BG="\\e]11;rgb:${COLOR:0:2}/${COLOR:2:2}/${COLOR:4:2}\\a" ;;
esac

# --- repaint only when the model OR its color changed (avoid flicker) ---
STATE_DIR="${TMPDIR:-/tmp}/claude-statusline-bg"
mkdir -p "$STATE_DIR" 2>/dev/null
STATE_FILE="$STATE_DIR/$SESSION_ID"
WANT="$MODEL_ID|$COLOR"
LAST=""
[ -f "$STATE_FILE" ] && LAST=$(cat "$STATE_FILE" 2>/dev/null)

if [ "$WANT" != "$LAST" ]; then
  # Find this session's terminal by walking up the process tree to a tty.
  find_terminal() {
    local pid=$1
    while [ -n "$pid" ] && [ "$pid" -gt 1 ] 2>/dev/null; do
      local t
      t=$(ps -o tty= -p "$pid" 2>/dev/null | tr -d ' ')
      if [ -n "$t" ] && [ "$t" != "?" ] && [ "$t" != "??" ]; then
        # ps may print "pts/3" (Linux) or "ttys003" (macOS); both live in /dev.
        case "$t" in
          /dev/*) echo "$t" ;;
          *)      echo "/dev/$t" ;;
        esac
        return 0
      fi
      pid=$(ps -o ppid= -p "$pid" 2>/dev/null | tr -d ' ')
    done
    return 1
  }
  TERM_DEV=$(find_terminal "$$")
  if [ -n "$TERM_DEV" ] && { : > "$TERM_DEV"; } 2>/dev/null; then
    printf '%b' "$BG" > "$TERM_DEV"
  elif { : > /dev/tty; } 2>/dev/null; then
    printf '%b' "$BG" > /dev/tty
  fi
  printf '%s' "$WANT" > "$STATE_FILE" 2>/dev/null
fi

# --- build the status line text (stdout) ---
DIR_LABEL=""
[ -n "$CUR_DIR" ] && DIR_LABEL=$(basename "$CUR_DIR")

BRANCH=""
if [ -n "$CUR_DIR" ] && command -v git >/dev/null 2>&1; then
  BRANCH=$(git -C "$CUR_DIR" rev-parse --abbrev-ref HEAD 2>/dev/null)
fi

LINE="${FG}● ${MODEL_NAME}${RESET}"
[ -n "$DIR_LABEL" ] && LINE="${LINE}  ${DIR_LABEL}"
[ -n "$BRANCH" ] && LINE="${LINE} (${BRANCH})"
printf '%b' "$LINE"
