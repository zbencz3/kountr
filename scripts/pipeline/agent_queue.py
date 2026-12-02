#!/usr/bin/env python3
"""The queue of approved issues: whose turn it is, and who is next.

    python3 scripts/pipeline/agent_queue.py turn --repo o/r --issue 12 --run-id 468 --github-output "$GITHUB_OUTPUT"
    python3 scripts/pipeline/agent_queue.py next --repo o/r --skip 12 --github-output "$GITHUB_OUTPUT"

One agent works at a time. GitHub's own "one at a time" setting keeps one job running and one waiting,
and cancels the waiting one when a third arrives, so three approvals close together lost the middle
one. The queue is therefore kept where it cannot be lost: on the issues themselves.

- An issue is in the queue while it carries the label `agent:queued`. Approval puts it there; the run
  that works on it takes it out when it ends, whatever the outcome.
- The order is the time the label was put on (GitHub's own record of it), oldest first. A new approval
  always joins at the back, so the front of the queue never changes under a run that is working.
- A run goes ahead only for the issue at the front. Any other approved issue's run ends at once and
  leaves the issue queued; the run at the front starts the next one when it finishes.

This file reads labels, times and run states. It never reads an issue's title or body.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

QUEUED = "agent:queued"
WORKFLOW_FILE = "gate-a.yml"
FREEZE_JOB = "Freeze the approved issue"
LAST = "9999"  # sorts after any real time: an issue whose label time cannot be read goes to the back


def joined_at(events: list[dict]) -> str:
    """When the issue last entered the queue: the newest time the label was put on."""
    times = [event.get("created_at") or "" for event in events
             if event.get("event") == "labeled" and (event.get("label") or {}).get("name") == QUEUED]
    return max(times) if any(times) else LAST


def in_order(fetch, certain: int | None = None) -> list[int]:
    """The numbers of the queued issues, front of the queue first.

    GitHub's lists lag behind a label that was just added. `certain` is an issue the caller is about to
    act on: it is looked up directly, which does not lag, and counts as queued when it carries the label
    even if the list has not caught up.
    """
    # All open issues, filtered here. Asking GitHub for "issues with this label" was seen to answer with
    # an empty list for several minutes after the label was added.
    issues = fetch("issues?state=open&per_page=100", pages=True)
    numbers = [issue["number"] for issue in issues
               if "pull_request" not in issue and type(issue.get("number")) is int
               and any(label.get("name") == QUEUED for label in issue.get("labels") or [])]
    if certain is not None and certain not in numbers:
        direct = fetch(f"issues/{certain}")
        if (direct.get("state") == "open" and "pull_request" not in direct
                and any(label.get("name") == QUEUED for label in direct.get("labels") or [])):
            numbers.append(certain)
    waiting = [(joined_at(fetch(f"issues/{number}/events?per_page=100", pages=True)), number) for number in numbers]
    return [number for _, number in sorted(waiting)]


def earlier_run(fetch, issue: int, run_id: int) -> int | None:
    """An older run that is already working on this same issue, if there is one.

    The owner can approve an issue twice, or start it by hand while it runs. The older run keeps the
    work; the newer one steps aside. A run that stopped before freezing anything (it was started by
    some other label) does not count.
    """
    runs = fetch(f"actions/workflows/{WORKFLOW_FILE}/runs?per_page=30").get("workflow_runs") or []
    for run in sorted(runs, key=lambda item: item.get("id") or 0):
        if run.get("status") == "completed" or run.get("display_title") != f"Issue #{issue}":
            continue
        if not type(run.get("id")) is int or run["id"] >= run_id:
            continue
        jobs = fetch(f"actions/runs/{run['id']}/jobs?per_page=30").get("jobs") or []
        if any(job.get("name") == FREEZE_JOB and job.get("conclusion") != "skipped" for job in jobs):
            return run["id"]
    return None


def turn(fetch, issue: int, run_id: int) -> tuple[bool, str]:
    """Whether this run may start the agent, and the reason in a sentence."""
    order = in_order(fetch, certain=issue)
    if issue not in order:
        return False, f"issue #{issue} is not in the queue (it has no `{QUEUED}` label)"
    if order[0] != issue:
        ahead = order.index(issue)
        return False, f"issue #{issue} is queued: {ahead} ahead of it, and #{order[0]} is at the front"
    older = earlier_run(fetch, issue, run_id)
    if older is not None:
        return False, f"run {older} is already working on issue #{issue}"
    return True, f"issue #{issue} is at the front of the queue"


def next_issue(fetch, skip: int | None = None) -> int | None:
    """The issue to start now. `skip` is the one whose run is ending, in case its label is still on."""
    return next((number for number in in_order(fetch) if number != skip), None)


def gh_fetch(repo: str):
    def fetch(path: str, pages: bool = False):
        command = ["gh", "api", f"repos/{repo}/{path}"] + (["--paginate", "--slurp"] if pages else [])
        result = subprocess.run(command, capture_output=True, text=True, check=False)
        if result.returncode != 0:
            raise SystemExit(f"::error::gh api {path.split('?')[0]} failed: {result.stderr.strip()}")
        loaded = json.loads(result.stdout)
        return [item for page in loaded for item in page] if pages else loaded

    return fetch


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("turn", "next"):
        command = commands.add_parser(name)
        command.add_argument("--repo", required=True)
        command.add_argument("--github-output", type=Path)
    commands.choices["turn"].add_argument("--issue", type=int, required=True)
    commands.choices["turn"].add_argument("--run-id", type=int, required=True)
    commands.choices["next"].add_argument("--skip", type=int)
    args = parser.parse_args(argv)
    fetch = gh_fetch(args.repo)

    if args.command == "turn":
        go, reason = turn(fetch, args.issue, args.run_id)
        lines = [f"go={'true' if go else 'false'}"]
    else:
        number = next_issue(fetch, args.skip)
        reason = f"next in the queue: issue #{number}" if number else "the queue is empty"
        lines = [f"next={number or ''}"]
    print(reason)
    if args.github_output:
        with args.github_output.open("a") as handle:
            handle.write("\n".join(lines) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
