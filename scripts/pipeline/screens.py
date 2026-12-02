#!/usr/bin/env python3
"""Prepare before/after screenshots for the agent's pull request.

    python3 scripts/pipeline/screens.py --before DIR --after DIR --out DIR \
        --repo owner/name --branch agent-screenshots --issue 12 --run 46725689649 --json-out screens.json

The pictures come from the job that builds and runs the agent's code, so they are untrusted files.
This script never opens them as anything but bytes: it accepts only PNG files with a plain name and a
sane size, copies them into a folder for one issue and one run, and writes the list the pull request
text is built from. The caller commits that folder to a branch that holds nothing but pictures.
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
from pathlib import Path

PNG = b"\x89PNG\r\n\x1a\n"
NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,60}\.png")
MAX_BYTES = 4 * 1024 * 1024
MAX_FILES = 12


def usable(path: Path) -> bool:
    """A real PNG with a plain name and a sane size. Symbolic links are not followed."""
    if path.is_symlink() or not path.is_file() or not NAME.fullmatch(path.name):
        return False
    size = path.stat().st_size
    if size < len(PNG) or size > MAX_BYTES:
        return False
    with path.open("rb") as handle:
        return handle.read(len(PNG)) == PNG


def pictures(directory: Path | None) -> dict[str, Path]:
    if directory is None or not directory.is_dir():
        return {}
    found = {path.name: path for path in sorted(directory.iterdir()) if usable(path)}
    return dict(list(found.items())[:MAX_FILES])


def collect(before: Path | None, after: Path | None, out: Path, repo: str, branch: str, issue: int, run: int) -> list[dict]:
    """Copy the usable pictures into out/issue-N/run-R/{before,after}/ and describe each screen."""
    old, new = pictures(before), pictures(after)
    folder = f"issue-{int(issue)}/run-{int(run)}"
    base = f"https://raw.githubusercontent.com/{repo}/{branch}/{folder}"
    screens = []
    for name in sorted(new):
        entry = {"name": name[:-4], "after": f"{base}/after/{name}", "before": None, "changed": True}
        (out / folder / "after").mkdir(parents=True, exist_ok=True)
        shutil.copyfile(new[name], out / folder / "after" / name)
        if name in old:
            (out / folder / "before").mkdir(parents=True, exist_ok=True)
            shutil.copyfile(old[name], out / folder / "before" / name)
            entry["before"] = f"{base}/before/{name}"
            entry["changed"] = old[name].read_bytes() != new[name].read_bytes()
        screens.append(entry)
    return screens


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--before", type=Path)
    parser.add_argument("--after", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--repo", required=True)
    parser.add_argument("--branch", required=True)
    parser.add_argument("--issue", type=int, required=True)
    parser.add_argument("--run", type=int, required=True)
    parser.add_argument("--json-out", type=Path, required=True)
    args = parser.parse_args(argv)
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", args.repo) or not re.fullmatch(r"[A-Za-z0-9_.-]+", args.branch):
        print("::error::unexpected repository or branch name")
        return 1
    screens = collect(args.before, args.after, args.out, args.repo, args.branch, args.issue, args.run)
    args.json_out.write_text(json.dumps(screens, indent=2) + "\n")
    print(f"{len(screens)} screen(s) prepared, {sum(1 for s in screens if s['changed'])} changed")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
