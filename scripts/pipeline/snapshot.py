#!/usr/bin/env python3
"""Gate A: freeze an issue at the moment the owner approves it.

    python3 scripts/pipeline/snapshot.py --issue issue.json --approved-by zbencz3 --comment-out body.md

The snapshot comment holds the cleaned title and body and a hash of both. Every later step reads the
task from this comment, never from the live issue, so an edit or a comment made after approval cannot
change what the agent was asked to do.

The text is taken from the event that carried the owner's label, not fetched afterwards, and when
triage has read the issue the text must still be the text triage read (`--triage-sha256`). An issue
edited after triage has to be triaged again before it can be approved.

Exit status: 0 on success, 2 when the issue changed after triage.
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
# The state line is the last line of the comment. Anchoring it there means text inside the frozen body
# can never be mistaken for it.
_STATE = re.compile(r"\n<!-- kountr:state (\{[^\n]*\}) -->\s*\Z")
_FENCED = re.compile(r"^(`{3,})text\n(.*?)\n\1$", re.DOTALL | re.MULTILINE)


BOT = "github-actions[bot]"
_TRIAGE_STATE = re.compile(r"\n<!-- kountr:triage-state (\{[^\n]*\}) -->\s*\Z")


def triage_digest(comments: list[dict]) -> str:
    """The hash the newest triage comment recorded for the text it read, or "" when there is none."""
    for comment in reversed(comments):
        user = comment.get("user") or {}
        if user.get("login") != BOT or user.get("type", "Bot") != "Bot":
            continue
        match = _TRIAGE_STATE.search(str(comment.get("body", "")))
        if match:
            try:
                return str(json.loads(match.group(1))["sha256"])
            except (ValueError, KeyError, TypeError):
                return ""
    return ""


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
    try:
        state = json.loads(state_match.group(1))
        task = {"number": int(state["issue"]), "title": title.group(1), "body": fenced.group(2)}
        recorded, approved_by = str(state["sha256"]), str(state["approved_by"])
    except (ValueError, KeyError, TypeError) as error:
        raise SnapshotError(f"the snapshot comment is malformed: {error}") from error
    if digest(task) != recorded:
        raise SnapshotError("the snapshot does not match its hash; it was edited after approval")
    return {**task, "sha256": recorded, "approved_by": approved_by}


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--issue", type=Path, required=True, help="the issue as JSON from the GitHub API")
    parser.add_argument("--approved-by", required=True)
    parser.add_argument("--comment-out", type=Path, required=True)
    parser.add_argument("--triage-sha256", default="", help="the hash triage recorded for the text it read, if any")
    parser.add_argument("--comments", type=Path, help="the issue's comments; the triage hash is read from them")
    parser.add_argument("--sha256-out", type=Path, help="write the snapshot's hash here")
    args = parser.parse_args(argv)
    raw = json.loads(args.issue.read_text())
    raw = raw.get("issue", raw)  # accepts the event payload as well as the issue object
    labels = [label["name"] if isinstance(label, dict) else label for label in raw.get("labels", [])]
    status = next((label for label in labels if label in ("ready-for-gate", "needs-info", "needs-human")), "not triaged")
    task = freeze(raw)
    if args.comments and not args.triage_sha256:
        args.triage_sha256 = triage_digest(json.loads(args.comments.read_text()))
    if args.triage_sha256 and args.triage_sha256 != digest(task):
        print("::error::the issue was edited after triage read it; triage it again before approving")
        return 2
    args.comment_out.write_text(comment(task, args.approved_by, status) + "\n")
    if args.sha256_out:
        args.sha256_out.write_text(digest(task) + "\n")
    print(f"snapshot of issue #{task['number']}: sha256 {digest(task)} (triage: {status})")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
