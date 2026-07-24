#!/usr/bin/env bash
# Installer for the Claude Code "tint background by model" statusLine.
# Works on Linux and macOS.
#
#   - Copies statusline-model-bg.sh into ~/.claude/
#   - Adds a "statusLine" entry to ~/.claude/settings.json (backing it up first)
#
# Re-running is safe (idempotent): it overwrites the script and re-points the
# statusLine at it. Any pre-existing statusLine is replaced (a backup is kept).
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SRC="$SCRIPT_DIR/statusline-model-bg.sh"
CLAUDE_DIR="${CLAUDE_CONFIG_DIR:-$HOME/.claude}"
DEST="$CLAUDE_DIR/statusline-model-bg.sh"
SETTINGS="$CLAUDE_DIR/settings.json"
CMD='~/.claude/statusline-model-bg.sh'
SETTER_SRC="$SCRIPT_DIR/model-bg-set.sh"
SETTER_DEST="$CLAUDE_DIR/model-bg-set.sh"
COLORS_SRC="$SCRIPT_DIR/model-bg-colors.json"
COLORS_DEST="$CLAUDE_DIR/model-bg-colors.json"
CMD_SRC="$SCRIPT_DIR/model-bg.md"
CMD_DEST="$CLAUDE_DIR/commands/model-bg.md"

# --- OS label (informational only; logic is identical on Linux/macOS) ---
case "$(uname -s)" in
  Linux)  OS="Linux" ;;
  Darwin) OS="macOS" ;;
  *)      OS="$(uname -s)" ;;
esac
echo "Installing Claude model-background statusLine ($OS)..."

# --- prerequisites ---
if ! command -v jq >/dev/null 2>&1; then
  echo "Error: 'jq' is required but not found." >&2
  echo "  macOS:  brew install jq" >&2
  echo "  Debian: sudo apt-get install jq" >&2
  echo "  Fedora: sudo dnf install jq" >&2
  exit 1
fi
if [ ! -f "$SRC" ]; then
  echo "Error: $SRC not found (run this script from the repo checkout)." >&2
  exit 1
fi

# --- install the scripts ---
mkdir -p "$CLAUDE_DIR"
cp "$SRC" "$DEST"
chmod +x "$DEST"
echo "Installed statusLine -> $DEST"

cp "$SETTER_SRC" "$SETTER_DEST"
chmod +x "$SETTER_DEST"
echo "Installed color setter -> $SETTER_DEST"

# --- install the /model-bg slash command ---
mkdir -p "$CLAUDE_DIR/commands"
cp "$CMD_SRC" "$CMD_DEST"
echo "Installed slash command -> $CMD_DEST (use: /model-bg)"

# --- install default colors (never overwrite an existing config) ---
if [ -f "$COLORS_DEST" ]; then
  echo "Kept existing colors -> $COLORS_DEST"
else
  cp "$COLORS_SRC" "$COLORS_DEST"
  echo "Installed default colors -> $COLORS_DEST"
fi

# --- patch settings.json ---
if [ -f "$SETTINGS" ]; then
  if ! jq empty "$SETTINGS" >/dev/null 2>&1; then
    echo "Error: $SETTINGS exists but is not valid JSON. Fix it and re-run." >&2
    exit 1
  fi
  backup="$SETTINGS.bak.$(date +%Y%m%d%H%M%S)"
  cp "$SETTINGS" "$backup"
  tmp="$(mktemp)"
  jq --arg cmd "$CMD" '.statusLine = {type: "command", command: $cmd}' "$SETTINGS" > "$tmp"
  mv "$tmp" "$SETTINGS"
  echo "Updated $SETTINGS (backup: $backup)"
else
  mkdir -p "$CLAUDE_DIR"
  jq -n --arg cmd "$CMD" '{statusLine: {type: "command", command: $cmd}}' > "$SETTINGS"
  echo "Created $SETTINGS"
fi

cat <<'EOF'

Done. Open a new Claude Code session (or run /statusline once to reload config),
then switch models with /model to see the background change.

Configure colors from inside Claude Code with the /model-bg command:

  /model-bg                      show current colors
  /model-bg set haiku 123456     set Haiku to #123456
  /model-bg set sonnet default   remove Sonnet's tint
  /model-bg reset opus           restore Opus default

...or from a shell with:  ~/.claude/model-bg-set.sh list

Notes:
  - Requires a terminal that supports OSC 11 (gnome-terminal, iTerm2, kitty, ...).
  - Works in real terminals only; IDE-hosted sessions have no tty to paint.
  - Colors live in ~/.claude/model-bg-colors.json.
EOF
