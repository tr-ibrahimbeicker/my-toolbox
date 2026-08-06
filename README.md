# my-toolbox

A collection of Git workflow scripts.

## Installation

### macOS / Linux

```bash
./install.sh
```

Symlinks all scripts into `~/.local/bin`. Make sure that directory is on your `PATH`:

```bash
export PATH="$HOME/.local/bin:$PATH"
```

### Windows

```powershell
./install.ps1
```

Generates a `.cmd` shim for each script in `%USERPROFILE%\.local\bin` and offers
to add that directory to your user `PATH`. If PowerShell blocks the script, run:

```powershell
powershell -ExecutionPolicy Bypass -File .\install.ps1
```

> Note: `merge-to-dev` uses Unix-only terminal modules (`termios`, `tty`) and
> will not run on native Windows Python — use WSL or Git Bash for that script.

## Requirements

- Python 3
- Git
- GitHub CLI (`gh`), logged in (only for `checkout-pr` with PR URLs)

---

## Scripts

### `merge-to-dev`

Interactive terminal tool for selecting and merging local branches into a `dev-environment` branch.

**What it does:**

1. Asks whether to create a fresh `dev-environment` from `upstream/master` or reuse the existing one
2. Lists your most recently checked-out local branches (start typing to search all local branches by name or commit subject; matches are capped to 10 at a time, so keep typing to narrow down)
3. Lets you select one or more branches with a keyboard-driven multi-select UI
4. Merges each selected branch into `dev-environment` with `--no-ff`

**Usage:**

```bash
merge-to-dev
```

**Controls:**

| Key            | Action                              |
|----------------|--------------------------------------|
| `↑` / `↓`     | Move cursor                         |
| Any letter/digit | Filter branches by name/subject   |
| `Backspace`    | Edit search query                   |
| `Space`        | Toggle branch selection             |
| `Enter`        | Confirm                             |
| `Ctrl+C`       | Cancel / exit                       |

---

### `deploy-to-dev`

Merges the current branch into `dev-environment` inside an isolated git worktree (so the branch checked out in your IDE is never touched), then builds and deploys it to the dev server. Only works inside the `appkong` or `combinator` repos.

**What it does:**

1. Asks whether to create a fresh `dev-environment` from `upstream/master` or reuse the existing one
2. Creates a git worktree at `<repo>.dev-environment` and merges your current branch into it with `--no-ff`
3. **appkong:** rsyncs the worktree to the dev server (excluding `node_modules`, `.git`, `.meteor/local`, `.meteor/dev_bundle`) and runs `run-appkong.sh` remotely, blocking until the remote `npm install` finishes
4. **combinator:** runs `mvn clean && mvn package` (skipping tests/lint) in the worktree, then rsyncs the resulting `cellar` jar to the dev server and restarts it

**Usage:**

```bash
deploy-to-dev
```

Run from inside the `appkong` or `combinator` repo, on the branch you want to deploy.

---

### `checkout-pr`

Checks out a branch from another developer's fork directly from a GitHub URL.

Accepts two URL formats:

- **PR URL** — resolves the fork and branch via `gh pr view` (requires `gh` to be logged in)
- **Branch URL** — derives everything from the URL, no API call needed

The branch is checked out locally as `{fork_owner}/{branch}`.

**Usage:**

```bash
checkout-pr https://github.com/owner/repo/pull/123
checkout-pr https://github.com/authordev/appkong/tree/branchname
checkout-pr   # prompts for URL if omitted
```

---

### `squash-branch`

Squashes all commits on the current branch into a single commit and pushes it to a branch, returning to the original branch.

**What it does:**

1. Resolves the PR branch name: the argument you passed, else the name saved from a previous run on this branch, else `{current-branch}-pr` — and saves it to git config (`branch.<current-branch>.squash-pr-branch`) for next time
2. Determines the remote from the target branch's tracking info (`branch.<target>.remote`, i.e. whatever remote `master`/`--target` actually tracks — your fork or TestRigor), falling back to `origin`
3. Fetches and checks out the latest `<target>`
4. If the PR branch already exists locally, reuses its last commit message; otherwise prompts you for a message, pre-filled with the current branch's last commit message as a placeholder
5. Deletes and recreates the PR branch off `<target>`, squash-merging your original branch into it
6. Commits with the resolved message and force-pushes to the resolved remote
7. Returns to the original branch

**Usage:**

```bash
squash-branch                          # creates/overwrites the saved (or default {current-branch}-pr) branch
squash-branch fix-issue-123            # creates/overwrites fix-issue-123, saving it for next time
squash-branch -t develop               # squash against develop instead of master
```

**Options:**

- `<branch>` — (optional) name of the target branch to create/overwrite (default: saved value from a previous run, else `{current-branch}-pr`)
- `--target <branch>` — base the squash against this branch instead of master (default: `master`)

Run from inside any Git repository while on the branch you want to squash.

---

### `claude-model-bg/`

A Claude Code statusLine that tints the terminal **background color by the active
model** (Opus / Sonnet / Haiku / Fable) and shows the model, directory, and git
branch in a status line. Self-contained — installs into `~/.claude/`, not
`~/.local/bin`:

```bash
cd claude-model-bg
./install.sh          # Linux / macOS
```

Requires `jq` and a terminal that supports OSC 11. See
[`claude-model-bg/README.md`](claude-model-bg/README.md) for details, colors,
customization, and how it works.
