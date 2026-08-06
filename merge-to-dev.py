#!/usr/bin/env python3
"""
Run from inside a git repository.
Lists the most recent local branches, lets you search/select one or more,
then checks out upstream/master and merges the selected branches.
"""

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


def get_branches():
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


def multiselect(options, initial_limit=None):
    """options: list of (name, subject) tuples. Typing filters the list by
    substring match against name/subject; arrows/space/enter behave as usual."""
    selected = set()
    cursor = 0
    query = ""
    prev_line_count = 0
    first_render = True

    max_visible = initial_limit or SHOW_BRANCHES

    def matches():
        if not query:
            return options
        q = query.lower()
        return [o for o in options if q in o[0].lower() or q in o[1].lower()]

    def visible():
        # Always cap the rendered list to a fixed size, regardless of query.
        # Terminal-height detection is unreliable across environments (tmux,
        # IDE terminals), so relying on it to bound the list risks the block
        # exceeding the visible screen, scrolling it, and breaking the
        # in-place redraw (leaving stale copies behind in scrollback).
        return matches()[:max_visible]

    # Hide cursor
    sys.stdout.write("\033[?25l")
    sys.stdout.flush()

    def build_lines():
        term_width = get_term_width()
        lines = []
        search_label = query if query else "\033[2m(type to filter)\033[22m"
        lines.append(f"Search: {search_label}")
        items = visible()
        total = len(matches())
        if not items:
            lines.append("  (no matching branches)")
        for i, (name, subject) in enumerate(items):
            mark = "x" if name in selected else " "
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
                lines.append(f"\033[1;32m> [{mark}] {label}\033[0m")
            else:
                lines.append(f"  [{mark}] {label}")
        if total > len(items):
            lines.append(f"\033[2m  …and {total - len(items)} more\033[22m")
        return lines

    def render():
        nonlocal prev_line_count, first_render
        lines = build_lines()
        out = []
        if not first_render:
            out.append(f"\033[{prev_line_count}A")
        first_render = False
        out.append("\033[J")
        out.append("\n".join(lines) + "\n")
        sys.stdout.write("".join(out))
        sys.stdout.flush()
        prev_line_count = len(lines)

    def show_error(message):
        sys.stdout.write("\033[1;31m" + message + "\033[0m\n")
        sys.stdout.flush()
        nonlocal prev_line_count
        prev_line_count += 1

    try:
        while True:
            render()
            items = visible()
            if items:
                cursor = max(0, min(cursor, len(items) - 1))
            else:
                cursor = 0
            key = read_key()

            if key == "\x1b[A":  # Up
                if cursor > 0:
                    cursor -= 1
            elif key == "\x1b[B":  # Down
                if items and cursor < len(items) - 1:
                    cursor += 1
            elif key == " ":
                if items:
                    name = items[cursor][0]
                    if name in selected:
                        selected.discard(name)
                    else:
                        selected.add(name)
            elif key in ("\x7f", "\x08"):  # Backspace
                query = query[:-1]
                cursor = 0
            elif key == "\r":
                if not selected:
                    render()
                    show_error("  Please select at least one branch.")
                    continue
                break
            elif key == "\x03":  # Ctrl+C
                sys.stdout.write("\n\033[?25h")
                sys.stdout.flush()
                sys.exit(1)
            elif len(key) == 1 and 32 <= ord(key) <= 126:
                query += key
                cursor = 0
    finally:
        sys.stdout.write("\033[?25h")
        sys.stdout.flush()

    return list(selected)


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
    if not git_ok():
        print("Error: not inside a git repository.", file=sys.stderr)
        sys.exit(1)

    print("Dev environment setup (arrows=move, enter=confirm):")
    print()
    mode = singleselect(["Create from master", "Use existing dev-environment"])
    print(f"Mode: {mode}")

    branches = get_branches()
    if not branches:
        print("No local branches found.", file=sys.stderr)
        sys.exit(1)

    print()
    print("Local branches (arrows=move, space=toggle, type to search, enter=confirm):")
    print()

    picked = multiselect(branches, initial_limit=SHOW_BRANCHES)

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
