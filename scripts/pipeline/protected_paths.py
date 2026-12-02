#!/usr/bin/env python3
"""Decide whether a set of changed files may come from the agent.

    git diff --cached --raw -z | python3 scripts/pipeline/protected_paths.py --files-out files.json --flags-out flags.txt

Protected paths need the owner's hand: purchases, app lock, the data models (a change there changes
the CloudKit schema for every installed copy), signing, and the pipeline's own rules and code. A change
to any of them stops the agent's work before it is pushed. Edits to existing tests are allowed but
reported, because weakening a test is the cheapest way to make a check pass.

The input is git's NUL-separated raw format. The line-based formats quote unusual file names, and a
quoted name would slip past every pattern here.

Exit status: 0 when nothing protected is touched, 1 otherwise.
"""
from __future__ import annotations

import argparse
import fnmatch
import json
import sys
from pathlib import Path

# Pattern -> why it is protected. Matched against the lower-cased path (the runner's and most
# developers' file systems ignore case). `*` crosses `/`, so "*.storekit" matches at any depth.
PROTECTED = {
    "kount/services/purchasemanager.swift": "purchases",
    "kount/utilities/progate.swift": "purchases",
    "kount/views/propaywallview.swift": "purchases",
    "*.storekit": "purchases",
    "kount/services/biometricsmanager.swift": "app lock",
    "kount/views/lockscreenview.swift": "app lock",
    "shared/models/*": "data models (CloudKit schema)",
    "shared/sharedmodelcontainer.swift": "data models (CloudKit schema)",
    "*.entitlements": "signing and capabilities",
    "*info.plist": "signing and capabilities",
    "project.yml": "project definition and signing",
    ".github/*": "the pipeline's workflows and forms",
    "scripts/*": "the pipeline's code",
    "site/*": "the pipeline's status page",
    # Agent rule files are honoured in any directory, so they are protected in any directory.
    ".claude/*": "the agent's own rules",
    "*/.claude/*": "the agent's own rules",
    "*.mcp.json": "the agent's own rules",
    "*claude.md": "the agent's own rules",
    "*claude.local.md": "the agent's own rules",
    "*agents.md": "the agent's own rules",
    "license": "license",
    "*/license": "license",
    "*package.resolved": "dependencies",
    "*.gitignore": "repository configuration",
    "*.gitattributes": "repository configuration",
    "*.gitmodules": "repository configuration",
}
TEST_DIRECTORIES = ("kounttests/", "kountuitests/")
SYMLINK, SUBMODULE = "120000", "160000"
MAX_FILES = 30


def reason_for(path: str) -> str | None:
    lowered = path.lower()
    for pattern, reason in PROTECTED.items():
        if fnmatch.fnmatchcase(lowered, pattern):
            return reason
    return None


def parse_raw(data: bytes) -> list[dict]:
    """Changes from `git diff --raw -z`: status letter, path and the new file mode.

    A record is ":<old mode> <new mode> <old id> <new id> <status>" followed by one path, or by two
    paths (old, new) for a rename or copy. Both paths of a rename are returned.
    """
    fields = data.decode("utf-8", errors="surrogateescape").split("\0")
    changes, index = [], 0
    while index < len(fields):
        header = fields[index]
        index += 1
        if not header.startswith(":"):
            continue
        parts = header[1:].split(" ")
        if len(parts) < 5:
            raise ValueError(f"unexpected record from git: {header!r}")
        status, mode = parts[4][0], parts[1]
        count = 2 if status in ("R", "C") else 1
        for path in fields[index:index + count]:
            changes.append({"status": status, "path": path, "mode": mode})
        index += count
    return changes


def parse_numstat(data: bytes) -> dict[str, int]:
    """Lines removed per file, from `git diff --numstat -z`. Binary files count as changed."""
    removed: dict[str, int] = {}
    fields = data.decode("utf-8", errors="surrogateescape").split("\0")
    index = 0
    while index < len(fields):
        parts = fields[index].split("\t")
        index += 1
        if len(parts) != 3:
            continue
        count = int(parts[1]) if parts[1].isdigit() else 1
        if parts[2]:
            removed[parts[2]] = count
        else:  # a rename: the old and new paths follow as separate fields
            for path in fields[index:index + 2]:
                removed[path] = count
            index += 2
    return removed


def printable(path: str) -> str:
    """A file name that is safe to print in a log line or a comment."""
    return "".join(ch if ch.isprintable() and ch not in "`\n\r" else "?" for ch in path)[:200]


def review(changes: list[dict], removed: dict[str, int] | None = None) -> dict:
    """What stops the change (violations) and what a reviewer should look at (flags).

    `removed` is lines removed per file. With it, adding a test to an existing file is not flagged;
    only changing or removing lines that were there is. Without it, every edit to a test file is.
    """
    violations, flags = [], []
    for change in changes:
        path, status, shown = change["path"], change["status"], printable(change["path"])
        if ".." in Path(path).parts or path.startswith("/") or not path:
            violations.append(f"{shown}: a path outside the repository")
            continue
        if change.get("mode") == SYMLINK:
            violations.append(f"{shown}: a symbolic link")
            continue
        if change.get("mode") == SUBMODULE:
            violations.append(f"{shown}: a git submodule")
            continue
        reason = reason_for(path)
        if reason:
            violations.append(f"{shown}: {reason}")
        elif path.lower().startswith(TEST_DIRECTORIES) and status in ("M", "D", "R"):
            if status == "M" and removed is not None and removed.get(path, 1) == 0:
                continue  # lines were only added
            verb = {"M": "changes or removes lines in", "D": "deletes", "R": "renames"}[status]
            flags.append(f"{shown}: {verb} an existing test file")
    files = {change["path"] for change in changes}
    if len(files) > MAX_FILES:
        violations.append(f"{len(files)} files changed; the agent's limit is {MAX_FILES}")
    if not files:
        violations.append("no files changed")
    return {"violations": sorted(set(violations)), "flags": sorted(set(flags))}


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--raw", type=Path, help="file with `git diff --raw -z` output (default: stdin)")
    parser.add_argument("--numstat", type=Path, help="file with `git diff --numstat -z` output for the same change")
    parser.add_argument("--flags-out", type=Path, help="write the reviewer flags here, one per line")
    parser.add_argument("--files-out", type=Path, help="write the changed files here as JSON: [[status, path], ...]")
    args = parser.parse_args(argv)
    data = args.raw.read_bytes() if args.raw else sys.stdin.buffer.read()
    changes = parse_raw(data)
    result = review(changes, parse_numstat(args.numstat.read_bytes()) if args.numstat else None)
    if args.flags_out:
        args.flags_out.write_text("".join(f"{flag}\n" for flag in result["flags"]))
    if args.files_out:
        args.files_out.write_text(json.dumps([[c["status"], printable(c["path"])] for c in changes]))
    for flag in result["flags"]:
        print(f"::notice::{flag}")
    for violation in result["violations"]:
        print(f"::error::protected: {violation}")
    return 1 if result["violations"] else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
