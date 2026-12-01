#!/usr/bin/env python3
"""Decide what the release workflow builds: the build number and the draft tester notes.

Runs in a job with no secrets. Everything it reads comes from git.

    python3 scripts/release/plan.py --repo . --today 261201 --github-output "$GITHUB_OUTPUT"

Build numbers are YYMMDDNN: the UTC date plus a two-digit counter for that day. The number is passed
to xcodebuild at build time and recorded as a tag (v<version>-build<number>); nothing is committed.
"""
from __future__ import annotations

import argparse
import base64
import re
import subprocess
import sys
import unicodedata
from datetime import datetime, timezone
from pathlib import Path

TAG = re.compile(r"^v(?P<version>\d+(?:\.\d+){1,2})-build(?P<build>\d{8})$")
MARKETING = re.compile(r"^\s*MARKETING_VERSION:\s*[\"']?(\d+(?:\.\d+){1,2})[\"']?\s*$", re.MULTILINE)
MERGE_SUBJECT = re.compile(r"^Merge pull request #(\d+) from \S+$")
SQUASH_SUBJECT = re.compile(r"^(?P<title>.+) \(#(?P<number>\d+)\)$")
CONVENTIONAL = re.compile(r"^(feat|fix|refactor|chore|docs|test|perf|ci|build|style|revert)(\([^)]*\))?!?:\s*", re.IGNORECASE)

MAX_NOTE_LINES = 20
# 20 lines of 140 characters stay well inside the 4000 characters App Store Connect allows.
MAX_LINE_LENGTH = 140
FEEDBACK_LINE = "Found a problem? Report it at https://github.com/zbencz3/kountr/issues/new/choose"


class PlanError(Exception):
    """The release cannot be planned; the message says why."""


def build_numbers(tags: list[str]) -> list[int]:
    """Build numbers recorded in release tags. Other tags are ignored."""
    numbers = []
    for tag in tags:
        match = TAG.match(tag.strip())
        if match:
            numbers.append(int(match.group("build")))
    return numbers


def next_build_number(today: str, existing: list[int], floor: int = 0) -> int:
    """The next YYMMDDNN for `today` (YYMMDD), above every number already used.

    `floor` is the highest build number known from outside git (builds uploaded before tags existed).
    """
    if not re.fullmatch(r"\d{6}", today):
        raise PlanError(f"today must be YYMMDD, got {today!r}")
    used = [n for n in existing if n // 100 == int(today)]
    counter = (max(used) % 100 + 1) if used else 1
    if counter > 99:
        raise PlanError(f"all 99 build numbers for {today} are used")
    number = int(today) * 100 + counter
    highest = max([floor, *existing], default=0)
    if number <= highest:
        raise PlanError(
            f"build number {number} is not above the highest one already used ({highest}); "
            "check the runner's clock and the release tags"
        )
    return number


def marketing_version(project_yml: str) -> str:
    match = MARKETING.search(project_yml)
    if not match:
        raise PlanError("MARKETING_VERSION not found in project.yml")
    return match.group(1)


def clean_line(text: str) -> str:
    """Make a pull request title safe to show to testers.

    Titles are written by people (and later by an agent working from an issue), so they are treated as
    data: control and invisible characters are dropped, the text is reduced to plain ASCII (App Store
    Connect rejects some typographic characters with a bare 409), and the length is capped.
    """
    text = re.sub(r"\s", " ", text)  # line breaks and tabs become spaces before control characters go
    text = unicodedata.normalize("NFKD", text)
    text = "".join(ch for ch in text if unicodedata.category(ch)[0] not in ("C", "M"))
    text = text.encode("ascii", "ignore").decode("ascii")
    text = re.sub(r"<!--.*?(-->|$)", "", text)
    text = re.sub(r"</?[A-Za-z][^>]*>", "", text)  # tags, but not "a < b and c > d"
    text = re.sub(r"(https?://|www\.)\S+", "", text)
    text = text.replace("`", "")
    text = re.sub(r"\s+", " ", text).strip()
    text = CONVENTIONAL.sub("", text)
    if len(text) > MAX_LINE_LENGTH:
        text = text[: MAX_LINE_LENGTH - 3].rstrip() + "..."
    return text[:1].upper() + text[1:]


def pull_request_titles(log: list[tuple[str, str]]) -> list[str]:
    """Titles of merged pull requests from (subject, body) pairs of first-parent commits, oldest first.

    A merge commit carries the title on the first line of its body; a squash merge carries it in the
    subject, followed by the pull request number. Commits pushed straight to main, and pull requests
    merged by rebase (which leave no such commit), are not listed.
    """
    titles = []
    for subject, body in log:
        subject = subject.strip()
        if MERGE_SUBJECT.match(subject):
            first = next((line for line in body.splitlines() if line.strip()), "")
            title = clean_line(first)
        else:
            squash = SQUASH_SUBJECT.match(subject)
            title = clean_line(squash.group("title")) if squash else ""
        if title and title not in titles:
            titles.append(title)
    return titles


def draft_notes(titles: list[str], version: str, build: int) -> str:
    """The "What to Test" draft. A person edits it in App Store Connect before external testers see it."""
    lines = [f"Kountr {version} (build {build})", ""]
    if titles:
        lines.append("Changes in this build:")
        shown = titles[-MAX_NOTE_LINES:]  # the newest ones
        lines.extend(f"- {title}" for title in shown)
        if len(titles) > len(shown):
            lines.append(f"- and {len(titles) - len(shown)} earlier changes")
    else:
        lines.append("No user-visible changes were recorded for this build.")
    lines.extend(["", FEEDBACK_LINE])
    return "\n".join(lines)


def git(repo: Path, *args: str) -> str:
    result = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, check=False)
    if result.returncode != 0:
        raise PlanError(f"git {' '.join(args)} failed: {result.stderr.strip()}")
    return result.stdout


def read_log(repo: Path, since_tag: str | None) -> list[tuple[str, str]]:
    revision = f"{since_tag}..HEAD" if since_tag else "HEAD"
    raw = git(repo, "log", "--first-parent", "--reverse", "--format=%s%x1f%b%x1e", revision)
    entries = []
    for record in raw.split("\x1e"):
        if record.strip():
            subject, _, body = record.strip("\n").partition("\x1f")
            entries.append((subject, body))
    return entries


def plan(repo: Path, today: str, floor: int) -> dict[str, str]:
    tags = git(repo, "tag", "--list").split()
    at_head = [t for t in git(repo, "tag", "--points-at", "HEAD").split() if TAG.match(t)]
    version = marketing_version((repo / "project.yml").read_text())
    if at_head:
        # The same commit never becomes two builds: a build number that changes without the code
        # changing tells testers nothing.
        return {"skip": "true", "reason": f"this commit is already released as {at_head[0]}"}

    release_tags = sorted((t for t in tags if TAG.match(t)), key=lambda t: int(TAG.match(t).group("build")))
    reachable = [t for t in release_tags if _is_ancestor(repo, t)]
    previous = reachable[-1] if reachable else None
    build = next_build_number(today, build_numbers(tags), floor)
    notes = draft_notes(pull_request_titles(read_log(repo, previous)), version, build)
    return {
        "skip": "false",
        "version": version,
        "build": str(build),
        "tag": f"v{version}-build{build}",
        "previous_tag": previous or "",
        "sha": git(repo, "rev-parse", "HEAD").strip(),
        "notes": notes,
    }


def _is_ancestor(repo: Path, tag: str) -> bool:
    result = subprocess.run(
        ["git", "-C", str(repo), "merge-base", "--is-ancestor", tag, "HEAD"], capture_output=True, check=False
    )
    return result.returncode == 0


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--repo", type=Path, default=Path("."))
    parser.add_argument("--today", default=datetime.now(timezone.utc).strftime("%y%m%d"), help="UTC date, YYMMDD")
    parser.add_argument("--floor", type=int, default=0, help="highest build number already uploaded")
    parser.add_argument("--github-output", type=Path, help="write the plan as step outputs to this file")
    args = parser.parse_args(argv)
    try:
        result = plan(args.repo, args.today, args.floor)
    except PlanError as error:
        print(f"::error::{error}")
        return 1

    notes = result.pop("notes", "")
    for key, value in result.items():
        print(f"{key}: {value}")
    if notes:
        print("--- draft notes ---")
        print(notes)
    if args.github_output:
        with args.github_output.open("a") as output:
            for key, value in result.items():
                output.write(f"{key}={value}\n")
            # Base64 so no character in a pull request title can break out of the output file format.
            output.write(f"notes_b64={base64.b64encode(notes.encode()).decode()}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
