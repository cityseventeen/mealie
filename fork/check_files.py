# ruff: noqa: T201
"""Fail when the fork changes an upstream file that fork/FILES.md does not list.

The base is the newest upstream release tag (vX.Y.Z) that HEAD contains. The working tree is compared
with it, so the check also sees changes that are not committed yet.

Usage: python fork/check_files.py [--base vX.Y.Z]
"""

import argparse
import re
import subprocess
import sys
from pathlib import Path

ROW = re.compile(r"^\|\s*`(?P<path>[^`]+)`\s*\|\s*(?P<added>\d+)\s*\|\s*(?P<removed>\d+)\s*\|\s*(?P<reason>.*?)\s*\|$")
RELEASE = re.compile(r"^v\d+\.\d+\.\d+$")

type Changes = dict[str, tuple[int, int]]


def git(repo: Path, *args: str) -> str:
    command = ["git", "-C", str(repo), "-c", "core.quotepath=off", *args]
    result = subprocess.run(command, capture_output=True, text=True, encoding="utf-8")
    if result.returncode != 0:
        raise SystemExit(f"git {' '.join(args)} failed: {result.stderr.strip()}")
    return result.stdout


def find_base(repo: Path) -> str:
    tags = git(repo, "tag", "--merged", "HEAD", "--sort=-version:refname").split()
    # `git describe` is not enough: after an update it can still pick the release the fork had before.
    if base := next((tag for tag in tags if RELEASE.match(tag)), None):
        return base
    raise SystemExit("No upstream release tag found. Run: git fetch upstream --tags")


def touched_upstream_files(repo: Path, base: str) -> Changes:
    """Lines added to and removed from each file that exists in `base`. Binary files count as 0 and 0."""
    upstream = set(git(repo, "ls-tree", "-r", "-z", "--name-only", base).split("\0"))
    changes: Changes = {}
    for line in git(repo, "diff", "--numstat", "--no-renames", "-z", base).split("\0"):
        if not line:
            continue
        added, removed, path = line.split("\t", 2)
        if path in upstream:
            changes[path] = (int(added) if added != "-" else 0, int(removed) if removed != "-" else 0)
    return changes


def registered_files(text: str) -> tuple[Changes, list[str]]:
    registered: Changes = {}
    problems: list[str] = []
    for line in text.splitlines():
        if not (match := ROW.match(line.strip())):
            continue
        path = match["path"]
        if path in registered:
            problems.append(f"{path}: listed twice in fork/FILES.md")
        if not match["reason"]:
            problems.append(f"{path}: no reason in fork/FILES.md")
        registered[path] = (int(match["added"]), int(match["removed"]))
    return registered, problems


def compare(touched: Changes, registered: Changes) -> list[str]:
    problems: list[str] = []
    for path, (added, removed) in sorted(touched.items()):
        if path not in registered:
            problems.append(f"{path}: changed (+{added} -{removed}) but not listed in fork/FILES.md")
        elif registered[path] != (added, removed):
            listed_added, listed_removed = registered[path]
            problems.append(f"{path}: listed as +{listed_added} -{listed_removed}, but it is +{added} -{removed}")
    for path in sorted(registered.keys() - touched.keys()):
        problems.append(f"{path}: listed in fork/FILES.md, but it is the same as upstream")
    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--base", help="upstream release tag to compare with")
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parent.parent)
    args = parser.parse_args(argv)

    base = args.base or find_base(args.repo)
    touched = touched_upstream_files(args.repo, base)
    registered, problems = registered_files((args.repo / "fork" / "FILES.md").read_text(encoding="utf-8"))
    problems += compare(touched, registered)

    if problems:
        print(f"Fork check failed against {base}:", *problems, sep="\n  ", file=sys.stderr)
        return 1

    lines = sum(added + removed for added, removed in touched.values())
    print(f"Fork check passed against {base}: {len(touched)} upstream files touched, {lines} lines.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
