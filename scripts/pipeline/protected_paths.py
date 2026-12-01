#!/usr/bin/env python3
"""Decide whether a set of changed files may come from the agent.

    git diff --name-status BASE HEAD | python3 scripts/pipeline/protected_paths.py --flags-out flags.txt

Protected paths need the owner's hand: purchases, app lock, the data models (a change there changes
the CloudKit schema for every installed copy), signing, and the pipeline's own rules and code. A change
to any of them stops the agent's work before it is pushed. Edits to existing tests are allowed but
reported, because weakening a test is the cheapest way to make a check pass.

Exit status: 0 when nothing protected is touched, 1 otherwise.
"""
from __future__ import annotations

import argparse
import fnmatch
import sys
from pathlib import Path

# Pattern -> why it is protected. `**` is not special here: fnmatch's `*` already crosses `/`.
PROTECTED = {
    "Kount/Services/PurchaseManager.swift": "purchases",
    "Kount/Utilities/ProGate.swift": "purchases",
    "Kount/Views/ProPaywallView.swift": "purchases",
    "*.storekit": "purchases",
    "Kount/Services/BiometricsManager.swift": "app lock",
    "Kount/Views/LockScreenView.swift": "app lock",
    "Shared/Models/*": "data models (CloudKit schema)",
    "Shared/SharedModelContainer.swift": "data models (CloudKit schema)",
    "*.entitlements": "signing and capabilities",
    "*Info.plist": "signing and capabilities",
    "project.yml": "project definition and signing",
    ".github/*": "the pipeline's workflows and forms",
    "scripts/*": "the pipeline's code",
    "site/*": "the pipeline's status page",
    ".claude/*": "the agent's own rules",
    ".mcp.json": "the agent's own rules",
    "CLAUDE.md": "the agent's own rules",
    "CLAUDE.local.md": "the agent's own rules",
    "LICENSE": "license",
    "*/LICENSE": "license",
    "*Package.resolved": "dependencies",
    ".gitignore": "repository configuration",
}
TEST_DIRECTORIES = ("KountTests/", "KountUITests/")
MAX_FILES = 30


def reason_for(path: str) -> str | None:
    for pattern, reason in PROTECTED.items():
        if fnmatch.fnmatchcase(path, pattern):
            return reason
    return None


def parse_name_status(text: str) -> list[tuple[str, str]]:
    """(status letter, path) pairs from `git diff --name-status`. A rename counts as both paths."""
    changes = []
    for line in text.splitlines():
        parts = line.split("\t")
        if len(parts) < 2 or not parts[0]:
            continue
        status = parts[0][0]
        for path in parts[1:]:
            changes.append((status, path))
    return changes


def review(changes: list[tuple[str, str]]) -> dict:
    """What stops the change (violations) and what a reviewer should look at (flags)."""
    violations, flags = [], []
    for status, path in changes:
        if ".." in Path(path).parts or path.startswith("/"):
            violations.append(f"{path}: a path outside the repository")
            continue
        reason = reason_for(path)
        if reason:
            violations.append(f"{path}: {reason}")
        elif path.startswith(TEST_DIRECTORIES) and status in ("M", "D", "R"):
            verb = {"M": "edits", "D": "deletes", "R": "renames"}[status]
            flags.append(f"{path}: {verb} an existing test")
    files = {path for _, path in changes}
    if len(files) > MAX_FILES:
        violations.append(f"{len(files)} files changed; the agent's limit is {MAX_FILES}")
    return {"violations": sorted(set(violations)), "flags": sorted(set(flags))}


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--name-status", type=Path, help="file with `git diff --name-status` output (default: stdin)")
    parser.add_argument("--flags-out", type=Path, help="write the reviewer flags here, one per line")
    args = parser.parse_args(argv)
    text = args.name_status.read_text() if args.name_status else sys.stdin.read()
    result = review(parse_name_status(text))
    if args.flags_out:
        args.flags_out.write_text("".join(f"{flag}\n" for flag in result["flags"]))
    for flag in result["flags"]:
        print(f"::notice::{flag}")
    for violation in result["violations"]:
        print(f"::error::protected: {violation}")
    return 1 if result["violations"] else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
