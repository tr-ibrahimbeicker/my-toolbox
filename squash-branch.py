#!/usr/bin/env python3
"""Squash all commits on the current branch into a fresh -pr branch and force push."""

import subprocess
import sys


def run(cmd, check=True):
    result = subprocess.run(cmd, capture_output=True, text=True)
    if check and result.returncode != 0:
        print(f"Error: {result.stderr.strip()}", file=sys.stderr)
        sys.exit(1)
    return result


def main():
    branch = run(["git", "rev-parse", "--abbrev-ref", "HEAD"]).stdout.strip()
    last_msg = run(["git", "log", "-1", "--pretty=%B"]).stdout.strip()
    pr_branch = f"{branch}-pr"

    print("--- Fetching latest from upstream master ---")
    run(["git", "checkout", "master"])
    run(["git", "pull", "upstream", "master"])

    print(f"--- Creating branch {pr_branch} ---")
    run(["git", "branch", "-D", pr_branch], check=False)
    run(["git", "checkout", "-b", pr_branch])

    print(f"--- Squash merging {branch} into {pr_branch} ---")
    run(["git", "merge", "--squash", branch])

    run(["git", "commit", "-m", last_msg])

    print("--- Force pushing to origin ---")
    run(["git", "push", "origin", pr_branch, "--force"])

    print(f"--- Returning to {branch} ---")
    run(["git", "checkout", branch])

    print("Done! Your squashed PR branch is live.")


if __name__ == "__main__":
    main()
