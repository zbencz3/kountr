#!/usr/bin/env python3
"""Find the agent's pull requests that main has overtaken, and decide what to do with each.

    python3 scripts/pipeline/overtaken.py --repo o/r [--github-output "$GITHUB_OUTPUT"]

An agent pull request is built from main as it was when the agent ran. When main moves and the two no
longer fit together, GitHub marks the pull request as conflicting and runs no checks on it at all. A
person could resolve the conflict by hand, but the pull request would then hold code nobody verified.
Instead the change is made again from the new main: the issue goes back into the queue, and its run
replaces the branch and updates the same pull request.

This script only reads, and prints numbers: the issues to redo, and the issues to hand to a person
because they were redone several times already. It takes nothing from a pull request but its number,
its branch name (matched against a fixed pattern) and whether it conflicts.
"""
from __future__ import annotations

import argparse
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import agent_queue  # noqa: E402

BOT = "github-actions[bot]"
BRANCH = re.compile(r"agent/issue-([1-9][0-9]{0,8})")
MARKER = "<!-- kountr:redo -->"
# Several agent changes waiting for a merge overtake each other one after another, so one redo is not
# enough; but a change that keeps conflicting needs a person to look at it.
MAX_REDOS = 3
BUSY = ("agent:queued",)  # already waiting for the agent: nothing to add


def conflicts(fetch, number: int, wait=time.sleep, tries: int = 6) -> bool | None:
    """True or False once GitHub has worked it out; None if it has not after a few tries.

    GitHub computes this in the background: right after main moves the answer is "not known yet".
    """
    for attempt in range(tries):
        mergeable = fetch(f"pulls/{number}").get("mergeable")
        if mergeable is not None:
            return mergeable is False
        if attempt + 1 < tries:
            wait(5)
    return None


def redos(comments: list[dict]) -> int:
    """How many times the pipeline already redid this issue's change. Only its own comments count."""
    return sum(1 for comment in comments
               if (comment.get("user") or {}).get("login") == BOT and str(comment.get("body", "")).startswith(MARKER))


def decide(fetch, repo: str, wait=time.sleep) -> dict:
    """{"redo": [issue numbers], "give_up": [issue numbers], "unknown": [pull request numbers]}."""
    result = {"redo": [], "give_up": [], "unknown": []}
    for pull in fetch("pulls?state=open&per_page=50"):
        head = pull.get("head") or {}
        match = BRANCH.fullmatch(str(head.get("ref", "")))
        # Only branches in this repository: a fork can name its branch anything.
        if not match or (head.get("repo") or {}).get("full_name") != repo:
            continue
        state = conflicts(fetch, pull["number"], wait)
        if state is None:
            result["unknown"].append(pull["number"])
            continue
        if not state:
            continue
        issue = int(match.group(1))
        about = fetch(f"issues/{issue}")
        labels = {label.get("name") for label in about.get("labels") or []}
        if about.get("state") != "open" or labels & set(BUSY):
            continue
        if redos(fetch(f"issues/{issue}/comments?per_page=100")) >= MAX_REDOS:
            if "needs-human" not in labels:
                result["give_up"].append(issue)
        else:
            result["redo"].append(issue)
    return {key: sorted(set(numbers)) for key, numbers in result.items()}


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--repo", required=True)
    parser.add_argument("--github-output", type=Path)
    args = parser.parse_args(argv)
    result = decide(agent_queue.gh_fetch(args.repo), args.repo)
    print(f"redo: {result['redo'] or 'none'}; hand to a person: {result['give_up'] or 'none'}; "
          f"not known yet (pull requests): {result['unknown'] or 'none'}")
    if args.github_output:
        with args.github_output.open("a") as handle:
            handle.write(f"redo={' '.join(map(str, result['redo']))}\n")
            handle.write(f"give_up={' '.join(map(str, result['give_up']))}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
