#!/usr/bin/env python3
"""Gate A: freeze an issue at the moment the owner approves it.

    python3 scripts/pipeline/snapshot.py --issue issue.json --approved-by zbencz3 --comment-out body.md

The snapshot comment holds the cleaned title and body and a hash of both. Every later step reads the
task from this comment, never from the live issue, so an edit or a comment made after approval cannot
change what the agent was asked to do. `verify` recomputes the hash from a comment's text.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sanitize  # noqa: E402

MARKER = "<!-- kountr:snapshot v1 -->"
_STATE = re.compile(r"<!-- kountr:state (\{.*?\}) -->", re.DOTALL)
_FENCED = re.compile(r"^(`{3,})text\n(.*?)\n\1$", re.DOTALL | re.MULTILINE)


class SnapshotError(Exception):
    """The snapshot is missing, malformed or does not match its hash."""


def freeze(issue: dict) -> dict:
    """The task as the pipeline will see it: number, cleaned title, cleaned body."""
    return {
        "number": int(issue["number"]),
        "title": sanitize.clean_title(issue.get("title")),
        "body": sanitize.clean_body(issue.get("body")),
    }


def digest(task: dict) -> str:
    canonical = json.dumps({key: task[key] for key in ("number", "title", "body")}, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(canonical.encode()).hexdigest()


def comment(task: dict, approved_by: str, triage_status: str) -> str:
    state = {"issue": task["number"], "sha256": digest(task), "approved_by": approved_by, "triage": triage_status}
    return "\n".join([
        MARKER,
        "### Approved for the agent (Gate A)",
        "",
        f"Approved by @{approved_by}. This is the task exactly as it stood at approval. "
        "Later edits and comments do not change it; to change the task, remove `agent:go`, edit the issue and approve again.",
        "",
        f"**{task['title']}**",
        "",
        sanitize.fence(task["body"]),
        "",
        f"`sha256: {state['sha256']}`",
        f"<!-- kountr:state {json.dumps(state, sort_keys=True)} -->",
    ])


def read(comment_body: str) -> dict:
    """Recover the task from a snapshot comment and check it against the recorded hash."""
    if not comment_body.startswith(MARKER):
        raise SnapshotError("not a snapshot comment")
    state_match = _STATE.search(comment_body)
    fenced = _FENCED.search(comment_body)
    title = re.search(r"^\*\*(.*)\*\*$", comment_body, re.MULTILINE)
    if not (state_match and fenced and title):
        raise SnapshotError("the snapshot comment is malformed")
    state = json.loads(state_match.group(1))
    task = {"number": state["issue"], "title": title.group(1), "body": fenced.group(2)}
    if digest(task) != state["sha256"]:
        raise SnapshotError("the snapshot does not match its hash; it was edited after approval")
    return {**task, "sha256": state["sha256"], "approved_by": state["approved_by"]}


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--issue", type=Path, required=True, help="the issue as JSON from the GitHub API")
    parser.add_argument("--approved-by", required=True)
    parser.add_argument("--comment-out", type=Path, required=True)
    args = parser.parse_args(argv)
    raw = json.loads(args.issue.read_text())
    labels = [label["name"] if isinstance(label, dict) else label for label in raw.get("labels", [])]
    status = next((label for label in labels if label in ("ready-for-gate", "needs-info", "needs-human")), "not triaged")
    task = freeze(raw)
    args.comment_out.write_text(comment(task, args.approved_by, status) + "\n")
    print(f"snapshot of issue #{task['number']}: sha256 {digest(task)} (triage: {status})")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
