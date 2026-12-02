#!/usr/bin/env python3
"""Decide whether a pull request needs the app to be built and tested.

    git diff --name-only -z HEAD^1 HEAD | python3 scripts/ci_changes.py --github-output "$GITHUB_OUTPUT"

Building the app and booting a simulator takes most of ten minutes. A pull request that only touches
the pipeline's scripts, workflows, documentation or status page cannot change what the app does, so
the build is skipped for it and the required check passes in seconds.

The rule is deliberately one-sided: the build is skipped only when EVERY changed file is on the short
list below. Any file not on it, including one this script has never heard of, means "build".
"""
from __future__ import annotations

import argparse
import fnmatch
import sys
from pathlib import Path

# Paths that cannot affect the app's build, its tests or the coverage gate.
NO_BUILD = (
    "docs/*",
    "site/*",
    "*.md",
    "LICENSE",
    "*/LICENSE",
    ".claude/*",
    ".github/ISSUE_TEMPLATE/*",
    ".github/CODEOWNERS",
    "scripts/release/*",
    "scripts/tests/*",
    "scripts/pipeline/*",
    "scripts/check_action_pins.py",
    "scripts/ci_changes.py",
    ".github/workflows/*",
)
# Exceptions inside those folders: files the macOS jobs themselves run.
ALWAYS_BUILD = (
    ".github/workflows/ci.yml",
    "scripts/pipeline/verify.sh",
    "scripts/pipeline/screenshots.sh",
)


def affects_app(path: str) -> bool:
    if path in ALWAYS_BUILD:
        return True
    return not any(fnmatch.fnmatchcase(path, pattern) for pattern in NO_BUILD)


def needs_build(paths: list[str]) -> tuple[bool, list[str]]:
    """Whether to build, and the files that are the reason. No changed files at all means build."""
    paths = [path for path in paths if path]
    if not paths:
        return True, []
    reasons = [path for path in paths if affects_app(path)]
    return bool(reasons), reasons


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--github-output", type=Path)
    args = parser.parse_args(argv)
    paths = sys.stdin.buffer.read().decode("utf-8", errors="surrogateescape").split("\0")
    build, reasons = needs_build(paths)
    if build:
        shown = ", ".join(repr(path)[1:-1] for path in reasons[:5]) or "no changed files were reported"
        print(f"The app will be built and tested: {shown}{' and more' if len(reasons) > 5 else ''}")
    else:
        print("No file that can affect the app changed. The build and tests are skipped.")
    if args.github_output:
        with args.github_output.open("a") as output:
            output.write(f"build={'true' if build else 'false'}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
