#!/usr/bin/env python3
"""Commit + push the current changes and reply to a GitHub PR review comment.

Given a GitHub PR review-comment URL, this:
  1. commits ALL changes in the current repo as "Addressing <commentUrl>"
  2. pushes HEAD to the branch's tracking remote (fallback: origin/<branch>)
  3. replies to the review comment with "[Change](<commitUrl>)"

Run it from inside the git repository whose changes you want to commit.

Usage:
    address-review-comment.py <review-comment-url>

Accepted URL forms:
    https://github.com/OWNER/REPO/pull/123/changes#r3182307765
    https://github.com/OWNER/REPO/pull/123#discussion_r3645358431

Requirements: git, gh (authenticated).
"""

import os
import re
import subprocess
import sys


def run(cmd, check=True, capture=True, env=None):
    result = subprocess.run(cmd, capture_output=capture, text=True, env=env)
    if check and result.returncode != 0:
        detail = (result.stderr or "").strip() if capture else f"(exit {result.returncode})"
        print(f"Error running {' '.join(cmd)}:\n{detail}", file=sys.stderr)
        sys.exit(1)
    return result


def git_env_with_tty():
    """Copy the environment, ensuring GPG_TTY is set so a signing pinentry
    prompt can find the terminal (needed for gpg-signed commits)."""
    env = os.environ.copy()
    if "GPG_TTY" not in env and sys.stdin.isatty():
        try:
            env["GPG_TTY"] = os.ttyname(sys.stdin.fileno())
        except OSError:
            pass
    return env


def die(msg):
    print(f"error: {msg}", file=sys.stderr)
    sys.exit(1)


def parse_url(url):
    m = re.search(r"github\.com/([^/]+)/([^/]+)/pull/(\d+)", url)
    if not m:
        die(f"could not parse OWNER/REPO/pull number from URL: {url}")
    owner, repo, pr = m.group(1), m.group(2), m.group(3)

    frag = url.split("#", 1)[1] if "#" in url else ""
    cm = re.search(r"r(\d+)", frag)
    if not cm:
        die(f"could not find review comment id (r<number>) in URL: {url}")
    return owner, repo, pr, cm.group(1)


def repo_slug_from_remote(remote):
    remote_url = run(["git", "remote", "get-url", remote]).stdout.strip()
    slug = re.sub(r"^(git@github\.com:|https://github\.com/)", "", remote_url)
    slug = re.sub(r"\.git$", "", slug)
    return slug


def main():
    if len(sys.argv) != 2 or sys.argv[1] in ("-h", "--help"):
        print(__doc__)
        sys.exit(0 if len(sys.argv) == 2 and sys.argv[1] in ("-h", "--help") else 1)

    url = sys.argv[1]

    if run(["git", "rev-parse", "--is-inside-work-tree"], check=False).returncode != 0:
        die("not inside a git repository (run this from the repo with your changes)")

    owner, repo, pr, comment_id = parse_url(url)
    print(f"repo={owner}/{repo} pr=#{pr} comment=r{comment_id}")

    # 1. Commit all changes.
    run(["git", "add", "-A"])
    if run(["git", "diff", "--cached", "--quiet"], check=False).returncode == 0:
        die("no staged changes to commit")
    # Run on the real terminal (capture=False) so a gpg-signing pinentry
    # prompt has a TTY; capturing output would make signing fail.
    run(["git", "commit", "-m", f"Addressing {url}"], capture=False, env=git_env_with_tty())
    sha = run(["git", "rev-parse", "HEAD"]).stdout.strip()
    print(f"committed {sha[:9]}")

    # 2. Push to origin/<current-branch> (inherit the terminal for any auth prompts).
    branch = run(["git", "rev-parse", "--abbrev-ref", "HEAD"]).stdout.strip()
    print(f"pushing {branch} -> origin/{branch}")
    run(["git", "push", "origin", f"HEAD:{branch}"], capture=False)

    # 3. Reply to the review comment with a link to the commit on origin.
    commit_url = f"https://github.com/{repo_slug_from_remote('origin')}/commit/{sha}"
    print(f"commit: {commit_url}")
    reply = run([
        "gh", "api", f"repos/{owner}/{repo}/pulls/{pr}/comments",
        "-f", f"body=[Change]({commit_url})",
        "-F", f"in_reply_to={comment_id}",
        "-q", ".html_url",
    ])
    print(f"replied: {reply.stdout.strip()}")


if __name__ == "__main__":
    main()
