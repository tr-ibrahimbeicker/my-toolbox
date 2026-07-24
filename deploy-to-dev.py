#!/usr/bin/env python3
"""
Run from inside the appkong or combinator git repository.
Merges the current branch into dev-environment inside an isolated git
worktree (so the repo/branch open in your IDE is left untouched), builds
the project, and pushes it to the dev server.
"""

import argparse
import os
import shutil
import subprocess
import sys
import tty
import termios

SSH_PORT = 8822
PRIVATE_KEY_PATH = os.path.expanduser("~/.ssh/id_ed25519")
SERVER = "57.154.210.19"
SSH_USER = "testrigor"

REMOTE_APPKONG_PATH = "/home/testrigor/appkong/"
REMOTE_CELLAR_PATH = "/home/testrigor/cellar/cellar.jar"

MVN_PACKAGE_ARGS = [
    "-DskipUTs=true",
    "-Dmaven.test.skip=true",
    "-Dpmd.skip=true",
    "-Dcpd.skip=true",
    "-Dspotbugs.skip=true",
    "-Dcheckstyle.skip=true",
]


def run(cmd, cwd=None, check=True):
    return subprocess.run(cmd, cwd=cwd, check=check, text=True, capture_output=True)


def run_live(cmd, cwd=None):
    """Run a long command with output streamed straight to the terminal
    (e.g. so npm install / mvn package progress is actually visible),
    and block until it finishes."""
    print(f"  $ {' '.join(cmd)}")
    result = subprocess.run(cmd, cwd=cwd)
    if result.returncode != 0:
        print(f"Error: command failed with exit code {result.returncode}: {' '.join(cmd)}", file=sys.stderr)
        sys.exit(1)


def git_ok():
    return run(["git", "rev-parse", "--git-dir"], check=False).returncode == 0


def read_key():
    fd = sys.stdin.fileno()
    old = termios.tcgetattr(fd)
    try:
        tty.setraw(fd)
        ch = sys.stdin.read(1)
        if ch == "\x1b":
            ch2 = sys.stdin.read(2)
            return ch + ch2
        return ch
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, old)


def singleselect(options):
    cursor = 0

    sys.stdout.write("\033[?25l")
    sys.stdout.flush()

    def render():
        for i, opt in enumerate(options):
            if i == cursor:
                sys.stdout.write(f"\033[1;32m> {opt}\033[0m\n")
            else:
                sys.stdout.write(f"  {opt}\n")
        sys.stdout.write(f"\033[{len(options)}A")
        sys.stdout.flush()

    try:
        while True:
            render()
            key = read_key()

            if key == "\x1b[A":  # Up
                if cursor > 0:
                    cursor -= 1
            elif key == "\x1b[B":  # Down
                if cursor < len(options) - 1:
                    cursor += 1
            elif key == "\r":
                break
            elif key == "\x03":  # Ctrl+C
                sys.stdout.write(f"\033[{len(options)}B\n")
                sys.stdout.write("\033[?25h")
                sys.stdout.flush()
                sys.exit(1)
    finally:
        sys.stdout.write(f"\033[{len(options)}B\n")
        sys.stdout.write("\033[?25h")
        sys.stdout.flush()

    return options[cursor]


def rsync(src, dest, extra_args=()):
    cmd = [
        "rsync", "-avzh",
        "-e", f"ssh -p {SSH_PORT} -i {PRIVATE_KEY_PATH}",
        "--progress",
        *extra_args,
        src,
        f"{SSH_USER}@{SERVER}:{dest}",
    ]
    run_live(cmd)


def ssh_run(remote_cmd):
    cmd = ["ssh", "-p", str(SSH_PORT), "-i", PRIVATE_KEY_PATH, f"{SSH_USER}@{SERVER}", remote_cmd]
    run_live(cmd)


def setup_worktree(repo_root, worktree_path, mode):
    # Start from a clean slate every run.
    existing = run(["git", "-C", repo_root, "worktree", "list", "--porcelain"]).stdout
    if any(line == f"worktree {worktree_path}" for line in existing.splitlines()):
        print(f"Removing stale worktree at {worktree_path}...")
        run(["git", "-C", repo_root, "worktree", "remove", "--force", worktree_path], check=False)
    if os.path.exists(worktree_path):
        shutil.rmtree(worktree_path)

    if mode == "Create fresh dev-environment from upstream/master":
        print("Fetching upstream...")
        result = run(["git", "-C", repo_root, "fetch", "upstream"], check=False)
        if result.returncode != 0:
            print(result.stderr.strip(), file=sys.stderr)
            sys.exit(1)

        print(f"Creating dev-environment worktree at {worktree_path} from upstream/master...")
        result = run(
            ["git", "-C", repo_root, "worktree", "add", "-B", "dev-environment", worktree_path, "upstream/master"],
            check=False,
        )
    else:
        branch_exists = run(["git", "-C", repo_root, "rev-parse", "--verify", "dev-environment"], check=False).returncode == 0
        if not branch_exists:
            print("Error: local branch 'dev-environment' does not exist yet. Run with 'Create fresh' first.", file=sys.stderr)
            sys.exit(1)

        print(f"Creating worktree at {worktree_path} from existing dev-environment...")
        result = run(["git", "-C", repo_root, "worktree", "add", worktree_path, "dev-environment"], check=False)

    if result.returncode != 0:
        print(result.stderr.strip(), file=sys.stderr)
        sys.exit(1)


def merge_current_branch(worktree_path, branch):
    print(f"Merging {branch} into dev-environment...")
    result = run(
        ["git", "-C", worktree_path, "merge", "--no-ff", branch, "-m", f"Merge branch '{branch}' into dev-environment"],
        check=False,
    )
    if result.returncode != 0:
        print(f"✗ Merge conflict merging {branch} into dev-environment.", file=sys.stderr)
        print(f"  Resolve it manually in {worktree_path}, then push/deploy from there.", file=sys.stderr)
        sys.exit(1)
    print(f"✓ Merged {branch}")


def deploy_appkong(worktree_path):
    print()
    print("Deploying appkong...")
    rsync(
        f"{worktree_path}/",
        REMOTE_APPKONG_PATH,
        extra_args=[
            "--exclude", "node_modules",
            "--exclude", ".git",
            "--exclude", ".meteor/local",
            "--exclude", ".meteor/dev_bundle",
        ],
    )
    # run-appkong.sh runs `meteor npm install` in the foreground, then
    # backgrounds the meteor process and tails its log until it prints
    # "App running at:" (or times out), so this blocks until the app is
    # actually confirmed serving requests, not just started.
    print("Waiting for remote npm install and app startup to finish...")
    ssh_run("./run-appkong.sh")


def deploy_combinator(worktree_path):
    print()
    print("Building cellar...")
    run_live(["mvn", "clean"], cwd=worktree_path)
    run_live(["mvn", "package", *MVN_PACKAGE_ARGS], cwd=worktree_path)

    jar_path = os.path.join(worktree_path, "cellar", "target", "cellar-0.0.1-SNAPSHOT-exec.jar")
    if not os.path.isfile(jar_path):
        print(f"Error: expected jar not found at {jar_path}", file=sys.stderr)
        sys.exit(1)

    print()
    print("Deploying cellar...")
    rsync(jar_path, REMOTE_CELLAR_PATH)
    ssh_run("nohup ./run-cellar.sh > /dev/null 2>&1 & sleep 1 && timeout 10 tail -f ~/cellar.logs || true")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    args = parser.parse_args()

    if not git_ok():
        print("Error: not inside a git repository.", file=sys.stderr)
        sys.exit(1)

    repo_root = run(["git", "rev-parse", "--show-toplevel"]).stdout.strip()
    project = os.path.basename(repo_root)

    if project not in ("appkong", "combinator"):
        print(f"Error: unsupported project '{project}'. Only appkong and combinator are supported.", file=sys.stderr)
        sys.exit(1)

    branch = run(["git", "-C", repo_root, "rev-parse", "--abbrev-ref", "HEAD"]).stdout.strip()
    if branch == "dev-environment":
        print("Error: current branch is already dev-environment, nothing to merge.", file=sys.stderr)
        sys.exit(1)

    print("Dev environment setup (arrows=move, enter=confirm):")
    print()
    mode = singleselect(["Create fresh dev-environment from upstream/master", "Use existing dev-environment"])
    print(f"Mode: {mode}")
    print()

    worktree_path = f"{repo_root}.dev-environment"
    setup_worktree(repo_root, worktree_path, mode)
    merge_current_branch(worktree_path, branch)

    if project == "appkong":
        deploy_appkong(worktree_path)
    else:
        deploy_combinator(worktree_path)

    print()
    print(f"Done. {repo_root} was left untouched on '{branch}'.")
    print(f"Merged dev-environment worktree kept at: {worktree_path}")


if __name__ == "__main__":
    main()
