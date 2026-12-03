#!/usr/bin/env python3
"""Keep the owner's GitHub Projects board in step with the pipeline.

    python3 scripts/pipeline/board.py column --labels "triaged,ready-for-gate" --state open
    python3 scripts/pipeline/board.py sweep --owner zbencz3 --project "Kountr pipeline" --repo zbencz3/kountr \
        --since 2026-11-25T00:00:00Z

The labels stay the source of truth; the board is a view of them. Each issue's card goes to the column its
labels and state say, and to "Agent working" while an agent run for it is under way. Every open issue, and
every issue closed in the last week, is placed each time: most label changes are made by the pipeline's own
workflow token, and those start no workflow, so reacting to single label events would miss them. This script
uses each issue's number, state and label names, never its title or body, and writes only the Status field.

The board belongs to the owner's account, so writing to it needs a token that can write to a user-owned
project (a classic personal token with only the `project` scope; fine-grained tokens cannot reach
user-owned projects). Without that token the workflow does nothing.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys

COLUMNS = ("Inbox", "Triage", "Needs approval", "Queued", "Agent working", "In review", "Merged", "Released")


def column(labels: list[str], state: str, state_reason: str = "", working: bool = False) -> str | None:
    """The column for an issue, or None when the board should leave the card where it is."""
    names = set(labels)
    if state == "closed":
        # Closed as done: merged, then Released once a build carried it (the release labels it `released`).
        # Closed as not planned: left where it was.
        if state_reason not in ("completed", ""):
            return None
        return "Released" if "released" in names else "Merged"
    if working:
        return "Agent working"
    if "agent:pr-open" in names and "agent:queued" not in names:
        return "In review"
    if "agent:queued" in names:
        return "Queued"
    if "ready-for-gate" in names and "agent:go" not in names:
        return "Needs approval"
    if names & {"triaged", "needs-info", "needs-human"}:
        return "Triage"
    return "Inbox"


def graphql(query: str, **variables) -> dict:
    command = ["gh", "api", "graphql", "-f", f"query={query}"]
    for name, value in variables.items():
        command += ["-F" if isinstance(value, int) else "-f", f"{name}={value}"]
    result = subprocess.run(command, capture_output=True, text=True, check=False)
    if result.returncode != 0:
        raise SystemExit(f"::error::GitHub's GraphQL API refused a board request: {result.stderr.strip()}")
    return json.loads(result.stdout)["data"]


FIND_PROJECT = """query($owner: String!) { user(login: $owner) { projectsV2(first: 20) { nodes { id title
  field(name: "Status") { ... on ProjectV2SingleSelectField { id options { id name } } } } } } }"""
ADD_ITEM = """mutation($project: ID!, $content: ID!) { addProjectV2ItemById(input: {projectId: $project, contentId: $content}) { item { id } } }"""
SET_STATUS = """mutation($project: ID!, $item: ID!, $field: ID!, $option: String!) { updateProjectV2ItemFieldValue(input:
  {projectId: $project, itemId: $item, fieldId: $field, value: {singleSelectOptionId: $option}}) { projectV2Item { id } } }"""


def rest(path: str) -> list | dict:
    result = subprocess.run(["gh", "api", "--paginate", "--slurp", path], capture_output=True, text=True, check=False)
    if result.returncode != 0:
        raise SystemExit(f"::error::gh api {path.split('?')[0]} failed: {result.stderr.strip()}")
    pages = json.loads(result.stdout)
    return [item for page in pages for item in (page if isinstance(page, list) else page.get("workflow_runs", []))]


def working_issues(runs: list[dict]) -> set[int]:
    """Issues with an agent run under way. Agent runs are named "Issue #N" (the number only) by gate-a.yml."""
    numbers = set()
    for run in runs:
        match = re.fullmatch(r"Issue #([1-9][0-9]{0,8})", str(run.get("display_title", "")))
        if match and run.get("status") in ("queued", "in_progress", "waiting", "requested", "pending"):
            numbers.add(int(match.group(1)))
    return numbers


def plan(issues: list[dict], working: set[int]) -> list[tuple[int, str, str]]:
    """(number, node id, column) for each issue whose card should be set. Pull requests are not cards."""
    moves = []
    for issue in issues:
        if "pull_request" in issue or type(issue.get("number")) is not int or not issue.get("node_id"):
            continue
        labels = [label.get("name", "") for label in issue.get("labels") or []]
        target = column(labels, str(issue.get("state", "")), str(issue.get("state_reason") or ""), issue["number"] in working)
        if target:
            moves.append((issue["number"], str(issue["node_id"]), target))
    return moves


def sweep(owner: str, project_title: str, repo: str, since: str) -> list[str]:
    projects = graphql(FIND_PROJECT, owner=owner)["user"]["projectsV2"]["nodes"]
    project = next((item for item in projects if item.get("title") == project_title), None)
    if not project or not project.get("field"):
        return [f"no project called {project_title!r} with a Status field; nothing to do"]
    options = {option["name"]: option["id"] for option in project["field"]["options"]}
    issues = rest(f"repos/{repo}/issues?state=open&per_page=100") + rest(f"repos/{repo}/issues?state=closed&since={since}&per_page=100")
    working = working_issues(rest(f"repos/{repo}/actions/workflows/gate-a.yml/runs?per_page=20"))
    done = []
    for number, node, target in plan(issues, working):
        if target not in options:
            done.append(f"#{number}: the board has no {target!r} column")
            continue
        # Adding an item that is already on the board returns the existing one.
        item = graphql(ADD_ITEM, project=project["id"], content=node)["addProjectV2ItemById"]["item"]["id"]
        graphql(SET_STATUS, project=project["id"], item=item, field=project["field"]["id"], option=options[target])
        done.append(f"#{number}: {target}")
    return done


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    look = commands.add_parser("column")
    look.add_argument("--labels", default="")
    look.add_argument("--state", default="open")
    look.add_argument("--state-reason", default="")
    look.add_argument("--working", action="store_true")
    move = commands.add_parser("sweep")
    move.add_argument("--owner", required=True)
    move.add_argument("--project", required=True)
    move.add_argument("--repo", required=True)
    move.add_argument("--since", required=True, help="closed issues changed since this time are swept too")
    args = parser.parse_args(argv)
    if args.command == "column":
        print(column([name for name in args.labels.split(",") if name], args.state, args.state_reason, args.working) or "(unchanged)")
    else:
        print("\n".join(sweep(args.owner, args.project, args.repo, args.since)) or "no issues to place")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
