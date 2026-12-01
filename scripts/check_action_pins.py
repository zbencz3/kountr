#!/usr/bin/env python3
"""Fail when a workflow uses an action that is not pinned to a full commit SHA.

A tag such as `@v4` can be moved to different code after review; a 40-character
commit SHA cannot. Local actions (`./...`) are exempt.

    python3 scripts/check_action_pins.py .github/workflows
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

USES = re.compile(r"^\s*(?:-\s*)?uses:\s*['\"]?([^\s'\"#]+)")
PINNED = re.compile(r"@[0-9a-f]{40}$")


def unpinned(text: str) -> list[tuple[int, str]]:
    """Return (line number, reference) for every unpinned `uses:` in a workflow."""
    problems = []
    for number, line in enumerate(text.splitlines(), start=1):
        match = USES.match(line)
        if not match:
            continue
        reference = match.group(1)
        if reference.startswith("./") or PINNED.search(reference):
            continue
        problems.append((number, reference))
    return problems


def main(argv: list[str]) -> int:
    if len(argv) != 1:
        print(__doc__)
        return 2
    failed = False
    for path in sorted(Path(argv[0]).glob("*.y*ml")):
        for number, reference in unpinned(path.read_text()):
            print(f"::error file={path},line={number}::{reference} is not pinned to a commit SHA")
            failed = True
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
