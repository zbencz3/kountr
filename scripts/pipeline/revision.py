#!/usr/bin/env python3
"""Turn the owner's "changes requested" review of an agent pull request into frozen feedback.

    python3 scripts/pipeline/revision.py request --issue 36 --pull 45 --reviewer zbencz3 \
        --body review-body.txt --inline review-comments.json --comments issue-comments.json \
        --comment-out comment.md [--github-output "$GITHUB_OUTPUT"]
    python3 scripts/pipeline/revision.py check --comments issue-comments.json [--github-output ...]

`request` writes the comment that records the review on the issue, with a hash of the feedback, the same
way Gate A records the approved task. The agent later works from that comment only: the live review, the
pull request thread and anything edited afterwards are never read again. A change gets at most
MAX_ROUNDS revisions; after that it is handed to a person.

`check` finds the newest such comment written by the pipeline and prints its hash, or fails.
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

BOT = "github-actions[bot]"
MARKER = "<!-- kountr:revision v1 -->"
MAX_ROUNDS = 2
MAX_FEEDBACK = 4000
MAX_INLINE = 20
_STATE = re.compile(r"\n<!-- kountr:revision-state (\{[^\n]*\}) -->\s*\Z")
_FENCED = re.compile(r"^(`{3,})text\n(.*?)\n\1$", re.DOTALL | re.MULTILINE)
_PATH = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_./ +-]{0,200}")


class RevisionError(Exception):
    """No usable revision request was found. The message says why."""


def is_bot(comment: dict) -> bool:
    user = comment.get("user") or {}
    return user.get("login") == BOT and user.get("type", "Bot") == "Bot"


def own_requests(comments: list[dict]) -> list[dict]:
    return [c for c in comments if is_bot(c) and str(c.get("body", "")).startswith(MARKER)]


def feedback(body: str, inline: object) -> str:
    """The review's text and its line comments, cleaned and capped. Empty when the review said nothing."""
    parts = []
    text = sanitize.clean_text(body, MAX_FEEDBACK)
    if text:
        parts.append(text)
    for item in (inline if isinstance(inline, list) else [])[:MAX_INLINE]:
        if not isinstance(item, dict):
            continue
        path = str(item.get("path") or "")
        if not _PATH.fullmatch(path) or ".." in path.split("/"):
            path = "(a file)"
        line = item.get("line") or item.get("original_line")
        where = f"{path} line {line}" if type(line) is int and line > 0 else path
        said = sanitize.clean_text(str(item.get("body") or ""), 1000)
        if said:
            parts.append(f"{where}:\n{said}")
    joined = "\n\n".join(parts)
    if len(joined) > MAX_FEEDBACK:
        joined = joined[:MAX_FEEDBACK].rstrip() + "\n[cut: the review was longer than the pipeline passes on]"
    return joined


def digest(issue: int, pull: int, text: str) -> str:
    canonical = json.dumps({"issue": issue, "pull": pull, "feedback": text}, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(canonical.encode()).hexdigest()


def comment(issue: int, pull: int, reviewer: str, text: str, round_number: int) -> str:
    state = {"issue": issue, "pull": pull, "round": round_number, "sha256": digest(issue, pull, text)}
    return "\n".join([
        MARKER,
        f"### Changes requested on #{pull} (revision {round_number} of {MAX_ROUNDS})",
        "",
        f"{sanitize.plain_line(reviewer, 40)} asked for changes. The agent will revise the same pull request, working from "
        "the approved task and the text below exactly as it stands now; later edits to the review are not read.",
        "",
        sanitize.fence(text),
        "",
        "[Live pipeline status](https://zbencz3.github.io/kountr/)",
        f"<!-- kountr:revision-state {json.dumps(state, sort_keys=True)} -->",
    ])


def read(body: str) -> dict:
    """{"issue", "pull", "round", "sha256", "feedback"} from a revision comment, or RevisionError."""
    state_match = _STATE.search(body)
    fenced = _FENCED.search(body)
    if not state_match or not fenced:
        raise RevisionError("the revision comment is not in the pipeline's format")
    try:
        state = json.loads(state_match.group(1))
    except ValueError as error:
        raise RevisionError("the revision comment's state line cannot be read") from error
    issue, pull, round_number = state.get("issue"), state.get("pull"), state.get("round")
    if not all(type(value) is int and value > 0 for value in (issue, pull, round_number)):
        raise RevisionError("the revision comment's state line is incomplete")
    text = fenced.group(2)
    if digest(issue, pull, text) != state.get("sha256"):
        raise RevisionError("the revision comment was changed after the pipeline wrote it")
    return {"issue": issue, "pull": pull, "round": round_number, "sha256": state["sha256"], "feedback": text}


def newest(comments: list[dict], expect_sha256: str = "") -> dict:
    """The newest revision request written by the pipeline. An unusable newest one is an error, not skipped."""
    mine = own_requests(comments)
    if not mine:
        raise RevisionError("no revision request by the pipeline was found")
    request = read(str(mine[-1].get("body", "")))
    if expect_sha256 and request["sha256"] != expect_sha256:
        raise RevisionError("the newest revision request is not the one this run was started for")
    return request


def for_prompt(request: dict) -> str:
    return request["feedback"]


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    ask = commands.add_parser("request")
    ask.add_argument("--issue", type=int, required=True)
    ask.add_argument("--pull", type=int, required=True)
    ask.add_argument("--reviewer", required=True)
    ask.add_argument("--body", type=Path, required=True)
    ask.add_argument("--inline", type=Path, required=True)
    ask.add_argument("--comments", type=Path, required=True)
    ask.add_argument("--comment-out", type=Path, required=True)
    ask.add_argument("--github-output", type=Path)
    look = commands.add_parser("check")
    look.add_argument("--comments", type=Path, required=True)
    look.add_argument("--github-output", type=Path)
    args = parser.parse_args(argv)
    comments = json.loads(args.comments.read_text())
    lines = []

    if args.command == "request":
        try:
            inline = json.loads(args.inline.read_text())
        except (OSError, ValueError):
            inline = []
        text = feedback(args.body.read_text() if args.body.exists() else "", inline)
        round_number = len(own_requests(comments)) + 1
        if not text:
            print("The review asked for changes but said nothing the agent could act on.")
            lines.append("action=empty")
        elif round_number > MAX_ROUNDS:
            print(f"This change was already revised {MAX_ROUNDS} times; it goes to a person.")
            lines.append("action=limit")
        else:
            args.comment_out.write_text(comment(args.issue, args.pull, args.reviewer, text, round_number) + "\n")
            print(f"revision {round_number} of {MAX_ROUNDS} for issue #{args.issue}")
            lines += ["action=revise", f"round={round_number}"]
    else:
        try:
            request = newest(comments)
        except RevisionError as error:
            print(f"::error::{error}")
            return 1
        print(f"revision {request['round']} for issue #{request['issue']}, feedback {request['sha256'][:12]}")
        lines.append(f"sha256={request['sha256']}")

    if args.github_output:
        with args.github_output.open("a") as handle:
            handle.write("\n".join(lines) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
