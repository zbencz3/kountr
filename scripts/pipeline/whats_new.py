#!/usr/bin/env python3
"""Check the What's New entry files before the app is built.

    python3 scripts/pipeline/whats_new.py [--repo DIR]

Every entry is its own file in Kount/Resources/WhatsNew/, named `<date>-issue-<number>.json` when the
change came from an issue and `<date>-<slug>.json` when it did not, so two changes made at the same
time never edit the same file. The app's unit tests check the same rules (KountTests/WhatsNewTests.swift);
this check gives the answer in a second instead of after a build, in words the agent can act on.

Prints one line per problem and exits 1 when there is any.
"""
from __future__ import annotations

import argparse
import datetime
import json
import re
import sys
from pathlib import Path

FOLDER = "Kount/Resources/WhatsNew"
OLD_FILE = "Kount/Resources/WhatsNew.json"
NAME = re.compile(r"(\d{4}-\d{2}-\d{2})-(?:issue-([1-9][0-9]*)|([a-z0-9]+(?:-[a-z0-9]+)*))\.json")
SLUG_LENGTH = range(3, 41)
MAX_TITLE, MAX_DETAIL = 60, 200


def parse_name(name: str) -> tuple[str, int | None] | None:
    """(date, issue number or None) for a well-formed file name, else None."""
    match = NAME.fullmatch(name)
    if not match:
        return None
    date, issue, slug = match.groups()
    try:
        datetime.date.fromisoformat(date)
    except ValueError:
        return None
    if slug is not None and (len(slug) not in SLUG_LENGTH or slug.startswith("issue-")):
        return None
    return date, int(issue) if issue else None


def problems(repo: Path) -> list[str]:
    found = []
    if (repo / OLD_FILE).exists():
        found.append(f"{OLD_FILE} is no longer read: put each entry in its own file in {FOLDER}/")
    folder = repo / FOLDER
    files = sorted(path for path in folder.iterdir() if path.is_file()) if folder.is_dir() else []
    if not files:
        found.append(f"{FOLDER}/ has no entry files")
    seen = {}
    for path in files:
        where = f"{FOLDER}/{path.name}"
        named = parse_name(path.name)
        if named is None:
            found.append(f"{where}: the name must be <date>-issue-<number>.json or <date>-<slug>.json")
            continue
        try:
            entry = json.loads(path.read_text())
        except (OSError, ValueError) as error:
            found.append(f"{where}: not valid JSON ({error})")
            continue
        if not isinstance(entry, dict):
            found.append(f"{where}: must hold one entry (a JSON object), not a list")
            continue
        title, detail = entry.get("title"), entry.get("detail")
        if not isinstance(title, str) or not title.strip() or not isinstance(detail, str) or not detail.strip():
            found.append(f"{where}: needs a title and a detail")
            continue
        if len(title) > MAX_TITLE or len(detail) > MAX_DETAIL:
            found.append(f"{where}: title at most {MAX_TITLE} characters, detail at most {MAX_DETAIL}")
        date, issue = named
        if entry.get("date") != date or entry.get("issue") != issue:
            found.append(f"{where}: the name says date {date}, issue {issue or 'none'}; the entry says "
                         f"date {entry.get('date')}, issue {entry.get('issue') or 'none'}")
        key = (entry.get("date"), title)
        if key in seen:
            found.append(f"{where}: the same title on the same day as {seen[key]}")
        seen[key] = path.name
    return found


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--repo", type=Path, default=Path("."))
    args = parser.parse_args(argv)
    found = problems(args.repo)
    for line in found:
        print(line)
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
