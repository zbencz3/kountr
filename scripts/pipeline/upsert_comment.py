#!/usr/bin/env python3
"""Post a comment on an issue, or replace the pipeline's earlier comment of the same kind.

    python3 scripts/pipeline/upsert_comment.py --repo o/r --issue 12 --body-file body.md --marker "<!-- kountr:triage -->"

Only a comment that starts with the marker AND was written by the Actions bot is replaced. A comment by
anyone else that copies the marker is ignored, so nobody can get their text adopted as the pipeline's.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

BOT = "github-actions[bot]"


def find_own(comments: list[dict], marker: str) -> int | None:
    """The id of the newest comment by the Actions bot that starts with `marker`."""
    own = [c for c in comments if c.get("user", {}).get("login") == BOT and c.get("body", "").startswith(marker)]
    return own[-1]["id"] if own else None


def gh(*args: str, body: str | None = None) -> str:
    result = subprocess.run(["gh", "api", *args], input=body, capture_output=True, text=True, check=False)
    if result.returncode != 0:
        raise SystemExit(f"::error::gh api {' '.join(args[:3])} failed: {result.stderr.strip()}")
    return result.stdout


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--repo", required=True)
    parser.add_argument("--issue", required=True)
    parser.add_argument("--body-file", type=Path, required=True)
    parser.add_argument("--marker", required=True)
    args = parser.parse_args(argv)
    body = args.body_file.read_text()
    if not body.startswith(args.marker):
        raise SystemExit("::error::the comment body does not start with its marker")
    pages = json.loads(gh(f"repos/{args.repo}/issues/{args.issue}/comments", "--paginate", "--slurp"))
    existing = find_own([comment for page in pages for comment in page], args.marker)
    payload = json.dumps({"body": body})
    if existing:
        gh("-X", "PATCH", f"repos/{args.repo}/issues/comments/{existing}", "--input", "-", body=payload)
        print(f"updated comment {existing}")
    else:
        gh("-X", "POST", f"repos/{args.repo}/issues/{args.issue}/comments", "--input", "-", body=payload)
        print("posted a new comment")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
