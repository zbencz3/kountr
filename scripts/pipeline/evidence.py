#!/usr/bin/env python3
"""Write the pull request the agent's work arrives in, or the comment that explains why there is none.

    python3 scripts/pipeline/evidence.py pr      --task task.json --result r1.json [--result r2.json] --checks checks.json \
        --files files.json --flags flags.txt --run-url URL --title-out title.txt --body-out body.md
    python3 scripts/pipeline/evidence.py failure --task task.json [--result ...] [--checks ...] --reason "..." \
        --run-url URL --body-out comment.md

Every input is data from an earlier job. `task.json` is re-read from the approval snapshot by the caller.
The agent's results and the check results come from jobs that handled the agent's output, so nothing in
them is trusted: numbers are coerced, names are cleaned, and the agent's final message is shown inside
a code fence, where Markdown does nothing.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import links  # noqa: E402
import sanitize  # noqa: E402

PR_MARKER = "<!-- kountr:evidence v1 -->"
FAILURE_MARKER = "<!-- kountr:agent-run -->"
MAX_MESSAGE = 3000


def quote(text: str) -> str:
    """The agent's words inside a code fence: links, images, mentions and markup are all inert there."""
    cleaned = sanitize.clean_text(text, MAX_MESSAGE)
    return sanitize.fence(cleaned) if cleaned else "(the agent left no message)"


def number(value: object, default: float = 0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def merge_results(results: list[dict], planning: dict | None = None) -> dict:
    """One summary for all attempts: turns, time and cost added up, the last attempt's message.

    `planning` is the plan step's run, if there was one: its turns, time and cost count, but it is not
    an attempt and its message is not the agent's final word.
    """
    results = [r for r in results if isinstance(r, dict)]
    summary = _merge(results)
    if isinstance(planning, dict):
        summary["planned"] = True
        summary["num_turns"] += int(number(planning.get("num_turns")))
        summary["duration_ms"] += int(number(planning.get("duration_ms")))
        summary["total_cost_usd"] = (summary["total_cost_usd"] or 0) + number(planning.get("total_cost_usd"))
    return summary


CONTEXT_PATH = re.compile(r"(CLAUDE\.md|\.claude/skills/[A-Za-z0-9._/-]{1,120}|docs/product/[A-Za-z0-9._/-]{1,120})")


def _merge(results: list[dict]) -> dict:
    merged = _totals(results)
    # Recorded only when the runs were traced; the key is left out otherwise, so "not recorded" differs from "none".
    if any("context_read" in r for r in results):
        seen = []
        for r in results:
            for path in r.get("context_read") or [] if isinstance(r.get("context_read"), list) else []:
                if isinstance(path, str) and CONTEXT_PATH.fullmatch(path) and ".." not in path.split("/") and path not in seen:
                    seen.append(path)
        merged["context_read"] = seen
    return merged


def context_section(agent: dict) -> str:
    """Which product and project context the agent opened. Empty when it was not recorded."""
    if "context_read" not in agent:
        return ""
    read = agent["context_read"]
    lines = ["## Context the agent read"]
    if read:
        lines.extend(f"- `{path}`" for path in read)
    else:
        lines.append("- None of `CLAUDE.md`, the `kountr-change` skill or `docs/product/`. Worth checking that the change "
                     "follows the product's words and design rules.")
    return "\n".join(lines + [""])


def _totals(results: list[dict]) -> dict:
    return {
        "model": sanitize.plain_line(str(results[-1].get("model", "unknown")), 60) if results else "unknown",
        "attempts": len(results),
        "num_turns": int(sum(number(r.get("num_turns")) for r in results)),
        "duration_ms": int(sum(number(r.get("duration_ms")) for r in results)),
        "total_cost_usd": sum(number(r.get("total_cost_usd")) for r in results) if results else None,
        "result": str(results[-1].get("result", "")) if results else "",
    }


def run_line(agent: dict) -> str:
    cost = agent.get("total_cost_usd")
    seconds = number(agent.get("duration_ms")) / 1000
    attempts = int(number(agent.get("attempts")))
    parts = [
        f"model `{agent.get('model', 'unknown')}`",
        *(["a plan"] if agent.get("planned") else []),
        f"{attempts} attempt{'s' if attempts != 1 else ''}",
        f"{int(number(agent.get('num_turns')))} turns",
        f"{seconds / 60:.1f} min" if seconds else "time unknown",
        f"${cost:.2f}" if isinstance(cost, (int, float)) else "cost unknown",
    ]
    return ", ".join(parts)


def checks_table(checks: object) -> str:
    if not isinstance(checks, list) or not checks:
        return "No checks were recorded."
    rows = ["| Check | Result |", "|---|---|"]
    for check in checks:
        if not isinstance(check, dict):
            continue
        mark = "passed" if check.get("passed") is True else "**failed**"
        detail = sanitize.plain_line(str(check.get("detail", "")), 160)
        rows.append(f"| {sanitize.plain_line(str(check.get('name', '')), 60)} | {mark}{' (' + detail + ')' if detail else ''} |")
    return "\n".join(rows)


def files_list(files: object) -> str:
    verbs = {"A": "added", "M": "changed", "D": "deleted", "R": "renamed", "C": "copied"}
    lines = []
    for entry in files if isinstance(files, list) else []:
        if isinstance(entry, list) and len(entry) == 2:
            name = str(entry[1]).replace("`", "?")
            lines.append(f"- `{name}` ({verbs.get(str(entry[0])[:1], 'changed')})")
    return "\n".join(lines) or "- (no files)"


SCREEN_URL = re.compile(r"https://raw\.githubusercontent\.com/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+/issue-\d+/run-\d+/(before|after)/[A-Za-z0-9][A-Za-z0-9._-]{0,60}\.png")


def screens_section(screens: object) -> str:
    """Before and after pictures, side by side. Only pictures stored by the pipeline itself are shown."""
    rows = []
    for screen in screens if isinstance(screens, list) else []:
        if not isinstance(screen, dict):
            continue
        name = re.sub(r"[^A-Za-z0-9._-]", "", str(screen.get("name", "")))[:60]
        after, before = str(screen.get("after") or ""), str(screen.get("before") or "")
        if not name or not SCREEN_URL.fullmatch(after) or (before and not SCREEN_URL.fullmatch(before)):
            continue
        left = f'<img src="{before}" width="240" alt="{name} before">' if before else "(new screen)"
        note = "changed" if screen.get("changed") is True else "same"
        rows.append(f'| `{name}` ({note}) | {left} | <img src="{after}" width="240" alt="{name} after"> |')
    if not rows:
        return ""
    changed = sum(1 for row in rows if "(changed)" in row)
    return "\n".join([
        "## Screens",
        f"{changed} of {len(rows)} screens look different from `main`. Captured in the job that runs the agent's code, "
        "so they are the agent's own report, like the checks above.",
        "",
        "<details><summary>Before and after</summary>",
        "",
        "| Screen | Before (`main`) | After (this change) |",
        "|---|---|---|",
        *rows,
        "",
        "</details>",
        "",
    ])


def task_fields(task: dict) -> dict:
    """The task as shown in a comment: an integer, a hex string and a plain name."""
    sha = str(task.get("sha256", ""))
    return {
        "number": int(number(task.get("number"))),
        "title": sanitize.plain_line(str(task.get("title", "")), 100),
        "sha": sha[:12] if re.fullmatch(r"[0-9a-f]{64}", sha) else "unknown",
        "approved_by": sanitize.plain_line(str(task.get("approved_by", "")), 40) or "the owner",
    }


def pr_title(task: dict) -> str:
    shown = task_fields(task)
    return shown["title"] or f"Changes for issue {shown['number']}"


def pr_body(task: dict, agent: dict, checks: object, files: object, flags: list[str], run_url: str, screens: object = None) -> str:
    shown = task_fields(task)
    sections = [
        PR_MARKER,
        f"Closes #{shown['number']}.",
        "",
        "This pull request was written by the coding agent from the approved task below. "
        "It cannot merge itself; a person reviews and merges.",
        "",
        "## Task",
        f"Issue #{shown['number']}, as approved by {shown['approved_by']} (snapshot `{shown['sha']}`).",
        "",
        "## What changed, in the agent's words",
        quote(agent.get("result", "")),
        "",
        "## Files",
        files_list(files),
        "",
        "## Checks run before this was opened",
        checks_table(checks),
        "",
        "These ran in a job that builds and runs the agent's code, so treat them as the agent's own report. "
        "The required CI checks on this pull request are the independent result.",
        "",
    ]
    pictures = screens_section(screens)
    if pictures:
        sections.append(pictures)
    context = context_section(agent)
    if context:
        sections.append(context)
    sections.append("## Where a reviewer should look")
    if flags:
        sections.extend(f"- {sanitize.plain_line(flag, 200)}" for flag in flags)
    else:
        sections.append("- No existing test was edited or removed.")
    sections.append("- Does the change do what the task asks, and nothing else?")
    sections.extend(["", "## Run", f"{run_line(agent)}. [Run log]({run_url}). {links.STATUS_LINK}."])
    return "\n".join(sections) + "\n"


def failure_comment(task: dict, agent: dict, checks: object, reason: str, run_url: str, pushed: bool) -> str:
    lines = [
        FAILURE_MARKER,
        "### The agent did not produce a pull request",
        "",
        f"**Why:** {sanitize.plain_line(reason, 400)}",
        "",
        "Checks:",
        checks_table(checks),
        "",
        "The agent's last message:",
        quote(agent.get("result", "")),
        "",
        f"Run: {run_line(agent)}. [Run log]({run_url}). {links.STATUS_LINK}.",
        "",
        "The issue is handed back to a person (`needs-human`). "
        + ("A branch was pushed but the pull request could not be opened; see the run log." if pushed else "Nothing was pushed."),
    ]
    return "\n".join(lines) + "\n"


def load(path: Path | None, default: object) -> object:
    if path is None or not path.exists():
        return default
    try:
        return json.loads(path.read_text())
    except ValueError:
        return default


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("pr", "failure"):
        command = commands.add_parser(name)
        command.add_argument("--task", type=Path, required=True)
        command.add_argument("--result", type=Path, action="append", default=[], help="one per attempt, in order")
        command.add_argument("--planning", type=Path, help="the plan step's result.json, if there was a plan")
        command.add_argument("--checks", type=Path)
        command.add_argument("--run-url", required=True)
        command.add_argument("--body-out", type=Path, required=True)
        if name == "pr":
            command.add_argument("--files", type=Path, required=True)
            command.add_argument("--flags", type=Path, required=True)
            command.add_argument("--title-out", type=Path, required=True)
            command.add_argument("--screens", type=Path, help="screens.json written by screens.py")
        else:
            command.add_argument("--reason", required=True)
            command.add_argument("--pushed", action="store_true")
    args = parser.parse_args(argv)
    task = load(args.task, {})
    task = task if isinstance(task, dict) else {}
    agent = merge_results([load(path, None) for path in args.result], load(args.planning, None))
    checks = load(args.checks, [])
    if args.command == "pr":
        flags = [line for line in args.flags.read_text().splitlines() if line.strip()] if args.flags.exists() else []
        args.title_out.write_text(pr_title(task) + "\n")
        args.body_out.write_text(pr_body(task, agent, checks, load(args.files, []), flags, args.run_url, load(args.screens, None)))
    else:
        args.body_out.write_text(failure_comment(task, agent, checks, args.reason, args.run_url, args.pushed))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
