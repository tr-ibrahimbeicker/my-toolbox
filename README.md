# my-toolbox

A collection of Git workflow scripts.

## Installation

```bash
./install.sh
```

Symlinks all scripts into `~/.local/bin`. Make sure that directory is on your `PATH`:

```bash
export PATH="$HOME/.local/bin:$PATH"
```

## Requirements

- Python 3
- Git
- `GITHUB_TOKEN` env var (only for `checkout-pr` with PR URLs)

---

## Scripts

### `merge-to-dev`

Interactive terminal tool for selecting and merging local branches into a `dev-environment` branch.

**What it does:**

1. Asks whether to create a fresh `dev-environment` from `upstream/master` or reuse the existing one
2. Lists your most recently checked-out local branches
3. Lets you select one or more branches with a keyboard-driven multi-select UI
4. Merges each selected branch into `dev-environment` with `--no-ff`

**Usage:**

```bash
merge-to-dev
merge-to-dev -n 15   # show 15 recent branches instead of 10
```

**Controls:**

| Key        | Action                  |
|------------|-------------------------|
| `↑` / `↓` | Move cursor             |
| `Space`    | Toggle branch selection |
| `Enter`    | Confirm                 |
| `Ctrl+C`   | Cancel / exit           |

---

### `checkout-pr`

Checks out a branch from another developer's fork directly from a GitHub URL.

Accepts two URL formats:

- **PR URL** — resolves the fork and branch via the GitHub API (requires `GITHUB_TOKEN`)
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

Squashes all commits on the current branch into a single commit, pushes it to a `{branch}-pr` branch, and returns to the original branch.

**What it does:**

1. Fetches latest `upstream/master` and checks it out
2. Creates a fresh `{branch}-pr` branch (deletes it first if it exists)
3. Squash-merges your original branch into it
4. Commits with the last commit message from the original branch
5. Force-pushes `{branch}-pr` to `origin`
6. Returns to the original branch

**Usage:**

```bash
squash-branch
```

Run from inside any Git repository while on the branch you want to squash.
