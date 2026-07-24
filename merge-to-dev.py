#!/usr/bin/env python3
"""
Run from inside a git repository.
Lists the 8 most recent local branches, lets you select one or more,
then checks out upstream/master and merges the selected branches.
"""

import argparse
import subprocess
import sys
import os
import tty
import termios

SHOW_BRANCHES = 10


def run(cmd, check=True):
    return subprocess.run(cmd, check=check, text=True, capture_output=True)


def git_ok():
    return run(["git", "rev-parse", "--git-dir"], check=False).returncode == 0


def get_branches(limit=SHOW_BRANCHES):
    # Build ordered list from reflog (most recently checked out first)
    reflog = run(["git", "reflog", "show", "--format=%gs", "HEAD"], check=False)
    seen = []
    for line in reflog.stdout.splitlines():
        if line.startswith("checkout: moving from "):
            branch = line.split(" to ", 1)[-1].strip()
            if branch not in seen:
                seen.append(branch)

    # Get all local branch names for filtering and fallback
    all_branches_result = run(["git", "branch", "--format=%(refname:short)"])
    all_branches = set(all_branches_result.stdout.strip().splitlines())

    ordered = [b for b in seen if b in all_branches]

    # Append any local branches not in reflog (e.g. never checked out)
    for b in all_branches:
        if b not in ordered:
            ordered.append(b)

    ordered = ordered[:limit]

    # Fetch commit subjects
    subjects = {}
    fmt = run(["git", "branch", "--format=%(refname:short)|%(subject)"])
    for line in fmt.stdout.strip().splitlines():
        if "|" in line:
            name, subject = line.split("|", 1)
            subjects[name.strip()] = subject.strip()

    return [(b, subjects.get(b, "")) for b in ordered]


def get_term_width():
    try:
        return os.get_terminal_size().columns
    except OSError:
        return 80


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


def multiselect(options):
    selected = [False] * len(options)
    cursor = 0

    # Hide cursor
    sys.stdout.write("\033[?25l")
    sys.stdout.flush()

    def render():
        term_width = get_term_width()
        for i, item in enumerate(options):
            name, subject = item if isinstance(item, tuple) else (item, "")
            mark = "x" if selected[i] else " "
            available = term_width - 6  # "  [x] " prefix
            if subject:
                subject_space = available - len(name) - 2
                if subject_space <= 0:
                    disp_name = name[:available - 1] + "…" if len(name) > available else name
                    label = disp_name
                else:
                    disp_subject = subject[:subject_space - 1] + "…" if len(subject) > subject_space else subject
                    label = f"{name}  \033[2m{disp_subject}\033[22m"
            else:
                disp_name = name[:available - 1] + "…" if len(name) > available else name
                label = disp_name
            if i == cursor:
                sys.stdout.write(f"\033[1;32m> [{mark}] {label}\033[0m\n")
            else:
                sys.stdout.write(f"  [{mark}] {label}\n")
        # Move cursor back up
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
            elif key == " ":
                selected[cursor] = not selected[cursor]
            elif key == "\r":
                if not any(selected):
                    # Show error below list
                    sys.stdout.write(f"\033[{len(options)}B")
                    sys.stdout.write("\033[1;31m  Please select at least one branch.\033[0m")
                    sys.stdout.write(f"\033[{len(options) + 1}A")
                    sys.stdout.flush()
                    continue
                break
            elif key == "\x03":  # Ctrl+C
                sys.stdout.write(f"\033[{len(options)}B\n")
                sys.stdout.write("\033[?25h")
                sys.stdout.flush()
                sys.exit(1)
    finally:
        # Move past the list and restore cursor
        sys.stdout.write(f"\033[{len(options)}B\n")
        sys.stdout.write("\033[?25h")
        sys.stdout.flush()

    return [
        (item[0] if isinstance(item, tuple) else item)
        for item, sel in zip(options, selected) if sel
    ]


def singleselect(options):
    cursor = 0

    sys.stdout.write("\033[?25l")
    sys.stdout.flush()

    def render():
        term_width = get_term_width()
        for i, opt in enumerate(options):
            available = term_width - 2  # "> " prefix
            disp = opt[:available - 1] + "…" if len(opt) > available else opt
            if i == cursor:
                sys.stdout.write(f"\033[1;32m> {disp}\033[0m\n")
            else:
                sys.stdout.write(f"  {disp}\n")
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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "-n", "--num-branches",
        type=int,
        default=SHOW_BRANCHES,
        metavar="N",
        help=f"number of recent branches to show (default: {SHOW_BRANCHES})",
    )
    args = parser.parse_args()

    if not git_ok():
        print("Error: not inside a git repository.", file=sys.stderr)
        sys.exit(1)

    print("Dev environment setup (arrows=move, enter=confirm):")
    print()
    mode = singleselect(["Create from master", "Use existing dev-environment"])
    print(f"Mode: {mode}")

    branches = get_branches(limit=args.num_branches)
    if not branches:
        print("No local branches found.", file=sys.stderr)
        sys.exit(1)

    print()
    print("Recent local branches (arrows=move, space=toggle, enter=confirm):")
    print()

    picked = multiselect(branches)

    print()
    print("Selected branch(es):")
    for branch in picked:
        print(f"  - {branch}")

    if mode == "Create from master":
        # Fetch upstream
        print()
        print("Fetching upstream...")
        result = run(["git", "fetch", "upstream"], check=False)
        if result.returncode != 0:
            print(result.stderr.strip(), file=sys.stderr)
            sys.exit(1)

        # Checkout upstream/master as dev-environment (overwrite if exists)
        print("Checking out upstream/master as dev-environment...")
        result = run(["git", "checkout", "-B", "dev-environment", "upstream/master"], check=False)
        if result.returncode != 0:
            print(result.stderr.strip(), file=sys.stderr)
            sys.exit(1)
    else:
        # Switch to the existing dev-environment branch
        print()
        print("Switching to existing dev-environment branch...")
        result = run(["git", "checkout", "dev-environment"], check=False)
        if result.returncode != 0:
            print(result.stderr.strip(), file=sys.stderr)
            sys.exit(1)

    # Merge each selected branch
    print()
    print("Merging selected branch(es) into master...")
    for branch in picked:
        print(f"  Merging {branch}...")
        result = run(
            ["git", "merge", "--no-ff", branch, "-m", f"Merge branch '{branch}' into dev-environment"],
            check=False,
        )
        if result.returncode == 0:
            print(f"  ✓ Merged {branch}")
        else:
            print(f"  ✗ Merge conflict on {branch} — resolve conflicts and continue manually.", file=sys.stderr)
            sys.exit(1)

    result = run(["git", "rev-parse", "--abbrev-ref", "HEAD"])
    print()
    print(f"Done. Current branch: {result.stdout.strip()}")


if __name__ == "__main__":
    main()
