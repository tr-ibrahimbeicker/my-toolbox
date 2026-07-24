# claude-model-bg

Tint your terminal **background color by the active Claude Code model**, so you
always know at a glance whether you're on Opus, Sonnet, Haiku, or Fable. Also
adds a small status line showing the model, current directory, and git branch.

Default colors (all dark, tuned for dark themes):

| Model  | Background            |
|--------|-----------------------|
| Haiku  | dark green `#0E2011`  |
| Sonnet | terminal default (no tint) |
| Opus   | dark purple `#261B38` |
| Fable  | dark golden `#332B0D` |

## Install (Linux / macOS)

```bash
./install.sh
```

The installer:

- copies `statusline-model-bg.sh` and `model-bg-set.sh` into `~/.claude/`,
- installs the `/model-bg` slash command into `~/.claude/commands/`,
- writes default colors to `~/.claude/model-bg-colors.json` (never overwriting an
  existing one),
- adds a `statusLine` entry to `~/.claude/settings.json` (existing settings are
  preserved; a timestamped backup is made).

Then open a new Claude Code session — or run `/statusline` once to reload config —
and switch models with `/model` to see it work.

## Configure colors from inside Claude Code

Use the `/model-bg` slash command:

```
/model-bg                     # show current colors
/model-bg set haiku 123456    # set Haiku background to #123456
/model-bg set sonnet default  # remove the tint for Sonnet
/model-bg reset opus          # restore Opus's default color
```

Changing the color of the **currently active** model repaints your terminal
immediately; other models take effect next time you switch to them. Colors are
stored in `~/.claude/model-bg-colors.json`, so they persist and are easy to sync.

You can also drive it from a shell:

```bash
~/.claude/model-bg-set.sh list
~/.claude/model-bg-set.sh set fable "#402A0A"
```

## Requirements

- [`jq`](https://jqlang.github.io/jq/) — `brew install jq` / `apt-get install jq` / `dnf install jq`
- A terminal emulator that supports **OSC 11** background-color sequences
  (gnome-terminal, iTerm2, kitty, Alacritty, WezTerm, …). Apple Terminal does not.
- A **real terminal** — IDE-hosted sessions (IntelliJ, VS Code's Claude panel)
  have no tty to paint and are silently skipped.

## Customize

Edit the `case "$MODEL_ID"` block in `~/.claude/statusline-model-bg.sh`. Each
`BG` value is an OSC 11 escape: `\e]11;rgb:RR/GG/BB\a` sets a color, `\e]111\a`
resets to the terminal default. `FG` is the ANSI color of the status-line dot.

## How it works (the non-obvious parts)

- **Why a statusLine, not a hook?** The obvious choice — a `ConfigChange` hook on
  the model setting — cannot work: `ConfigChange` only notifies your *other* open
  sessions of an external settings-file change, never the session that ran
  `/model`. A `statusLine` command re-runs *inside the active session* whenever
  the model changes, so it's the only in-session trigger.
- **Reaching the terminal.** statusLine (like hooks) runs with no controlling
  terminal, and its stdout is the status-line text — so escape sequences can't
  reach the screen that way. The script walks up its own process tree to the
  parent `claude` process, which *is* attached to a tty (`pts/N` on Linux,
  `ttysNNN` on macOS), and writes the OSC 11 sequence directly to that device.
- **No flicker.** statusLine renders often, so the script records the last-applied
  model per session (`$TMPDIR/claude-statusline-bg/<session_id>`) and only
  repaints when the model actually changes.

## Uninstall

```bash
rm ~/.claude/statusline-model-bg.sh
# then remove the "statusLine" key from ~/.claude/settings.json
# (a pre-install backup was saved as settings.json.bak.<timestamp>)
```
