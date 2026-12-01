#!/usr/bin/env python3
"""Write the pull request the agent's work arrives in, or the comment that explains why there is none.

    python3 scripts/pipeline/evidence.py pr      --task task.json --run run.json --name-status files.txt \
        --flags flags.txt --run-url URL --title-out title.txt --body-out body.md
    python3 scripts/pipeline/evidence.py failure --task task.json --run run.json --reason "..." \
        --run-url URL --body-out comment.md

`run.json` is what the agent job recorded: the agent's own result (cost, turns, final message) and the
result of the build and tests. Ordinary code writes every word here except the agent's final message,
which is quoted as plain text.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sanitize  # noqa: E402

PR_MARKER = "<!-- kountr:evidence v1 -->"
FAILURE_MARKER = "<!-- kountr:agent-run -->"
MAX_MESSAGE = 3000


def quote(text: str) -> str:
    """The agent's words as a plain-text quotation: no links that notify or fetch, no markup that hides."""
    cleaned = sanitize.clean_text(text, MAX_MESSAGE).replace("@", "@​")
    return "\n".join(f"> {line}" if line else ">" for line in cleaned.splitlines()) or "> (the agent left no message)"


def run_line(run: dict) -> str:
    agent = run.get("agent", {})
    cost = agent.get("total_cost_usd")
    seconds = (agent.get("duration_ms") or 0) / 1000
    parts = [
        f"model `{agent.get('model', 'unknown')}`",
        f"{agent.get('num_turns', '?')} turns",
        f"{seconds / 60:.1f} min" if seconds else "time unknown",
        f"${cost:.2f}" if isinstance(cost, (int, float)) else "cost unknown",
    ]
    return ", ".join(parts)


def checks_table(run: dict) -> str:
    checks = run.get("checks", [])
    if not checks:
        return "No checks were recorded."
    rows = ["| Check | Result |", "|---|---|"]
    for check in checks:
        mark = "passed" if check.get("passed") else "**failed**"
        detail = sanitize.plain_line(check.get("detail", ""), 160)
        rows.append(f"| {sanitize.plain_line(check.get('name', ''), 60)} | {mark}{' (' + detail + ')' if detail else ''} |")
    return "\n".join(rows)


def files_list(name_status: str) -> str:
    verbs = {"A": "added", "M": "changed", "D": "deleted", "R": "renamed"}
    lines = []
    for line in name_status.splitlines():
        parts = line.split("\t")
        if len(parts) >= 2 and parts[0]:
            lines.append(f"- `{parts[-1]}` ({verbs.get(parts[0][0], parts[0])})")
    return "\n".join(lines) or "- (no files)"


def pr_title(task: dict) -> str:
    return sanitize.plain_line(task["title"], 100) or f"Changes for issue {task['number']}"


def pr_body(task: dict, run: dict, name_status: str, flags: list[str], run_url: str) -> str:
    sections = [
        PR_MARKER,
        f"Closes #{task['number']}.",
        "",
        "This pull request was written by the coding agent from the approved task below. "
        "It cannot merge itself; a person reviews and merges.",
        "",
        "## Task",
        f"Issue #{task['number']}, as approved by {task.get('approved_by', 'the owner')} "
        f"(snapshot `{task['sha256'][:12]}`).",
        "",
        "## What changed, in the agent's words",
        quote(run.get("agent", {}).get("result", "")),
        "",
        "## Files",
        files_list(name_status),
        "",
        "## Checks run before this was opened",
        checks_table(run),
        "",
        "## Where a reviewer should look",
    ]
    if flags:
        sections.extend(f"- {sanitize.plain_line(flag, 200)}" for flag in flags)
    else:
        sections.append("- No existing test was edited or removed.")
    sections.append("- Does the change do what the task asks, and nothing else?")
    sections.extend(["", "## Run", f"{run_line(run)}. [Run log]({run_url})."])
    return "\n".join(sections) + "\n"


def failure_comment(task: dict, run: dict, reason: str, run_url: str) -> str:
    lines = [
        FAILURE_MARKER,
        "### The agent did not produce a pull request",
        "",
        f"**Why:** {sanitize.plain_line(reason, 400)}",
        "",
        "Checks:",
        checks_table(run),
        "",
        "The agent's last message:",
        quote(run.get("agent", {}).get("result", "")),
        "",
        f"Run: {run_line(run)}. [Run log]({run_url}).",
        "",
        "The issue is handed back to a person (`needs-human`). Nothing was pushed.",
    ]
    return "\n".join(lines) + "\n"


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("pr", "failure"):
        command = commands.add_parser(name)
        command.add_argument("--task", type=Path, required=True)
        command.add_argument("--run", type=Path, required=True)
        command.add_argument("--run-url", required=True)
        command.add_argument("--body-out", type=Path, required=True)
        if name == "pr":
            command.add_argument("--name-status", type=Path, required=True)
            command.add_argument("--flags", type=Path, required=True)
            command.add_argument("--title-out", type=Path, required=True)
        else:
            command.add_argument("--reason", required=True)
    args = parser.parse_args(argv)
    task = json.loads(args.task.read_text())
    run = json.loads(args.run.read_text()) if args.run.exists() else {}
    if args.command == "pr":
        flags = [line for line in args.flags.read_text().splitlines() if line.strip()] if args.flags.exists() else []
        args.title_out.write_text(pr_title(task) + "\n")
        args.body_out.write_text(pr_body(task, run, args.name_status.read_text(), flags, args.run_url))
    else:
        args.body_out.write_text(failure_comment(task, run, args.reason, args.run_url))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
