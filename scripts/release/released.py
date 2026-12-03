#!/usr/bin/env python3
"""Find the issues whose change went out in a release, so each can be told and labelled `released`.

    python3 scripts/release/released.py --repo . --since v1.0-build26120101 --until <sha> --owner zbencz3 --name kountr

The pull requests in a release are the merge commits on main's first-parent line between the previous release
tag and the released commit; GitHub writes their subjects ("Merge pull request #39 from ..."). For each, GitHub
itself says which issues it closed (its closing references). Only numbers are used: no title, body or branch.

Prints one issue number per line. With no previous release there is nothing to compare with, and nothing is printed.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

MERGE = re.compile(r"^Merge pull request #([1-9][0-9]{0,8}) from ")
CLOSING = """query($owner: String!, $name: String!, $number: Int!) { repository(owner: $owner, name: $name) {
  pullRequest(number: $number) { merged closingIssuesReferences(first: 10) { nodes { number repository { nameWithOwner } } } } } }"""


def merged_pulls(subjects: list[str]) -> list[int]:
    """Pull request numbers from merge commit subjects, oldest first, each once."""
    numbers = []
    for subject in subjects:
        match = MERGE.match(subject)
        if match and int(match.group(1)) not in numbers:
            numbers.append(int(match.group(1)))
    return numbers


def closed_issues(answers: list[dict], repo: str) -> list[int]:
    """Issue numbers closed by merged pull requests, in this repository only, each once."""
    numbers = []
    for answer in answers:
        pull = ((answer or {}).get("repository") or {}).get("pullRequest") or {}
        if not pull.get("merged"):
            continue
        for node in (pull.get("closingIssuesReferences") or {}).get("nodes") or []:
            number = node.get("number")
            if type(number) is int and (node.get("repository") or {}).get("nameWithOwner") == repo and number not in numbers:
                numbers.append(number)
    return numbers


def subjects_between(repo: Path, since: str, until: str) -> list[str]:
    result = subprocess.run(["git", "-C", str(repo), "log", "--first-parent", "--reverse", "--format=%s", f"{since}..{until}"],
                            capture_output=True, text=True, check=False)
    if result.returncode != 0:
        raise SystemExit(f"::error::git log {since}..{until} failed: {result.stderr.strip()}")
    return result.stdout.splitlines()


def ask(owner: str, name: str, number: int) -> dict:
    result = subprocess.run(["gh", "api", "graphql", "-f", f"query={CLOSING}", "-f", f"owner={owner}", "-f", f"name={name}",
                             "-F", f"number={number}"], capture_output=True, text=True, check=False)
    if result.returncode != 0:
        print(f"::warning::could not read the closing issues of #{number}: {result.stderr.strip()}")
        return {}
    return json.loads(result.stdout).get("data") or {}


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--repo", type=Path, default=Path("."))
    parser.add_argument("--since", default="", help="the previous release tag; empty for the first release")
    parser.add_argument("--until", required=True, help="the released commit")
    parser.add_argument("--owner", required=True)
    parser.add_argument("--name", required=True)
    args = parser.parse_args(argv)
    if not args.since:
        return 0
    pulls = merged_pulls(subjects_between(args.repo, args.since, args.until))
    for number in closed_issues([ask(args.owner, args.name, pull) for pull in pulls], f"{args.owner}/{args.name}"):
        print(number)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
