#!/usr/bin/env python3
"""Check out a branch from a GitHub PR URL or branch URL."""

import os
import re
import subprocess
import sys
import urllib.request
import json


def run(cmd, check=True):
    result = subprocess.run(cmd, capture_output=True, text=True)
    if check and result.returncode != 0:
        print(f"Error: {result.stderr.strip()}", file=sys.stderr)
        sys.exit(1)
    return result


def github_api(path, token):
    url = f"https://api.github.com{path}"
    req = urllib.request.Request(url, headers={
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
    })
    with urllib.request.urlopen(req) as resp:
        return json.loads(resp.read())


def to_ssh_url(owner, repo):
    return f"git@github.com:{owner}/{repo}.git"


def resolve_pr(owner, repo, pr_number, token):
    print(f"Fetching PR #{pr_number} info from {owner}/{repo}...")
    pr = github_api(f"/repos/{owner}/{repo}/pulls/{pr_number}", token)
    fork_owner = pr["head"]["repo"]["owner"]["login"]
    fork_repo = pr["head"]["repo"]["name"]
    branch = pr["head"]["ref"]
    return fork_owner, to_ssh_url(fork_owner, fork_repo), branch


def resolve_branch_url(owner, repo, branch):
    return owner, to_ssh_url(owner, repo), branch


def main():
    if len(sys.argv) >= 2:
        url = sys.argv[1]
    else:
        url = input("GitHub URL (PR or branch): ").strip()
        if not url:
            print("Error: no URL provided.", file=sys.stderr)
            sys.exit(1)

    pr_match = re.match(r"https://github\.com/([^/]+)/([^/]+)/pull/(\d+)", url)
    branch_match = re.match(r"https://github\.com/([^/]+)/([^/]+)/tree/(.+)", url)

    if pr_match:
        token = os.environ.get("GITHUB_TOKEN")
        if not token:
            print("Error: GITHUB_TOKEN environment variable is not set", file=sys.stderr)
            sys.exit(1)
        owner, repo, pr_number = pr_match.groups()
        fork_owner, fork_clone_url, branch = resolve_pr(owner, repo, pr_number, token)
    elif branch_match:
        owner, repo, branch = branch_match.groups()
        fork_owner, fork_clone_url, branch = resolve_branch_url(owner, repo, branch)
    else:
        print("Error: URL must be a GitHub PR or branch URL", file=sys.stderr)
        print("  PR URL:     https://github.com/owner/repo/pull/123", file=sys.stderr)
        print("  Branch URL: https://github.com/owner/repo/tree/branch-name", file=sys.stderr)
        sys.exit(1)

    local_branch = f"{fork_owner}/{branch}"

    print(f"Branch:       {branch}")
    print(f"Fork owner:   {fork_owner}")
    print(f"Local branch: {local_branch}")

    # Add remote or ensure it uses SSH
    existing = run(["git", "remote"]).stdout.split()
    if fork_owner not in existing:
        print(f"Adding remote '{fork_owner}' -> {fork_clone_url}")
        run(["git", "remote", "add", fork_owner, fork_clone_url])
    else:
        current_url = run(["git", "remote", "get-url", fork_owner]).stdout.strip()
        if current_url != fork_clone_url:
            print(f"Updating remote '{fork_owner}' URL to {fork_clone_url}")
            run(["git", "remote", "set-url", fork_owner, fork_clone_url])
        else:
            print(f"Remote '{fork_owner}' already exists, skipping.")

    print(f"Fetching {fork_owner}/{branch}...")
    run(["git", "fetch", fork_owner, branch])

    # Check if local branch already exists
    existing_branches = run(["git", "branch"]).stdout
    if local_branch in [b.strip().lstrip("* ") for b in existing_branches.splitlines()]:
        print(f"Branch '{local_branch}' already exists, checking it out.")
        run(["git", "checkout", local_branch])
    else:
        run(["git", "checkout", "-b", local_branch, f"{fork_owner}/{branch}"])

    print(f"Done. Now on branch '{local_branch}'.")


if __name__ == "__main__":
    main()
