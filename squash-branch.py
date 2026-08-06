#!/usr/bin/env python3
"""Squash all commits on the current branch into a fresh -pr branch and force push."""

import argparse
import subprocess
import sys


def run(cmd, check=True):
    result = subprocess.run(cmd, capture_output=True, text=True)
    if check and result.returncode != 0:
        print(f"Error: {result.stderr.strip()}", file=sys.stderr)
        sys.exit(1)
    return result


def get_git_config(key):
    result = run(["git", "config", "--get", key], check=False)
    return result.stdout.strip() or None


def set_git_config(key, value):
    run(["git", "config", key, value])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pr_branch", nargs="?", help="name of the branch where the squashed commit will go (default: saved value, or <current-branch>-pr)")
    parser.add_argument("--target", default="master", help="target branch to base the squash off (default: master)")
    args = parser.parse_args()

    branch = run(["git", "rev-parse", "--abbrev-ref", "HEAD"]).stdout.strip()
    target = args.target

    pr_branch_key = f"branch.{branch}.squash-pr-branch"
    saved_pr_branch = get_git_config(pr_branch_key)
    pr_branch = args.pr_branch or saved_pr_branch or f"{branch}-pr"
    if pr_branch != saved_pr_branch:
        set_git_config(pr_branch_key, pr_branch)

    exists = run(["git", "rev-parse", "--verify", target], check=False).returncode == 0
    if not exists:
        print(f"Error: branch '{target}' does not exist.", file=sys.stderr)
        sys.exit(1)

    pr_branch_exists = run(["git", "rev-parse", "--verify", pr_branch], check=False).returncode == 0
    if pr_branch_exists:
        commit_msg = run(["git", "log", "-1", "--pretty=%B", pr_branch]).stdout.strip()
        print(f"--- Reusing commit message from existing {pr_branch} ---")
    else:
        last_msg = run(["git", "log", "-1", "--pretty=%B"]).stdout.strip()
        entered = input(f"Commit message for new PR branch [{last_msg}]: ").strip()
        commit_msg = entered or last_msg

    target_remote = get_git_config(f"branch.{target}.remote") or "origin"
    push_remote = get_git_config(f"branch.{pr_branch}.remote") or "origin"

    print(f"--- Fetching latest from {target_remote} {target} ---")
    run(["git", "checkout", target])
    run(["git", "pull", target_remote, target])

    print(f"--- Creating branch {pr_branch} ---")
    run(["git", "branch", "-D", pr_branch], check=False)
    run(["git", "checkout", "-b", pr_branch])

    print(f"--- Squash merging {branch} into {pr_branch} ---")
    run(["git", "merge", "--squash", branch])

    run(["git", "commit", "-m", commit_msg])

    print(f"--- Force pushing to {push_remote} ---")
    run(["git", "push", push_remote, pr_branch, "--force"])

    print(f"--- Returning to {branch} ---")
    run(["git", "checkout", branch])

    print("Done! Your squashed PR branch is live.")


if __name__ == "__main__":
    main()
