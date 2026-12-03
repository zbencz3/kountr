#!/usr/bin/env python3
"""Run the coding agent once on one task. It edits files in the current directory and nothing else.

    python3 scripts/pipeline/agent_run.py --prompt prompt.md --result-out result.json --budget 1.00

This is the only place the model credential is used, so nothing here executes what the agent writes:
no build, no tests, no project generation. Those run in a later job that holds no secret.

What the agent can do:
  - Read, search, edit and write files inside the checkout. Restricted mode confines the file tools to
    the working directory and refuses writes to settings, git and tool-configuration files.
  - Nothing else. No shell or other code-running tool, no web access, no MCP servers; the repository's
    own settings and hooks are not loaded; anything that would need a permission prompt is denied.

Exit status: 0 when the agent finished normally, 1 otherwise. `result.json` is written either way.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import usage  # noqa: E402

# The agent's whole toolbox. Anything not listed here does not exist in its session.
TOOLS = ("Read", "Glob", "Grep", "Edit", "Write")
# For planning: the agent can look, not touch.
READ_ONLY_TOOLS = ("Read", "Glob", "Grep")
# Named again as denied, in case a future version adds a tool under a new default.
DANGEROUS_TOOLS = ("Bash", "BashOutput", "KillShell", "NotebookEdit", "Task", "Agent", "WebSearch", "WebFetch",
                   "Read", "Write", "Edit", "Glob", "Grep")
CREDENTIALS = ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "CLAUDE_CODE_OAUTH_TOKEN")
MAX_MESSAGE = 4000


def denied(allowed: tuple[str, ...]) -> str:
    return ",".join(tool for tool in DANGEROUS_TOOLS if tool not in allowed)


def claude_command(model: str, max_turns: int, budget: float, tools: tuple[str, ...] = TOOLS, trace: bool = False) -> list[str]:
    """The exact command line. The prompt goes in on standard input, never on the command line.

    With `trace`, the agent's session is printed as a stream of events (one JSON object per line) instead of
    one final object, so the files it read can be recorded. The final result event has the same fields.
    """
    return [
        "claude", "-p",
        "--restricted",
        "--tools", ",".join(tools),
        "--allowedTools", ",".join(tools),
        "--disallowedTools", denied(tools),
        "--strict-mcp-config",
        "--permission-mode", "dontAsk",
        "--model", model,
        "--max-turns", str(max_turns),
        "--max-budget-usd", f"{budget:.2f}",
        *(["--output-format", "stream-json", "--verbose"] if trace else ["--output-format", "json"]),
    ]


def events_of(stdout: str) -> list[dict]:
    """The session's events from stream output (one JSON object per line). Unreadable lines are skipped."""
    events = []
    for line in stdout.splitlines():
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if isinstance(event, dict):
            events.append(event)
    return events


# What counts as the product and project context the agent was pointed at (CLAUDE.md, the skill, docs/product).
CONTEXT = ("CLAUDE.md", ".claude/skills/", "docs/product/")
MAX_CONTEXT = 30


def failed_tool_calls(events: list[dict]) -> set[str]:
    """Ids of tool calls whose result came back as an error (for example a Read of a file that does not exist)."""
    failed = set()
    for event in events:
        message = event.get("message") if event.get("type") == "user" else None
        for block in (message or {}).get("content") or [] if isinstance(message, dict) else []:
            if isinstance(block, dict) and block.get("type") == "tool_result" and block.get("is_error"):
                failed.add(str(block.get("tool_use_id", "")))
    return failed


def context_read(events: list[dict], workdir: str) -> list[str]:
    """The context files the agent opened with Read, as paths relative to its checkout, in the order first read.

    Only reads that succeeded count: an attempt to read a file that is not there is not context.
    """
    root = os.path.realpath(workdir)
    failed = failed_tool_calls(events)
    seen = []
    for event in events:
        message = event.get("message") if event.get("type") == "assistant" else None
        for block in (message or {}).get("content") or [] if isinstance(message, dict) else []:
            if not isinstance(block, dict) or block.get("type") != "tool_use" or block.get("name") != "Read":
                continue
            if str(block.get("id", "")) in failed:
                continue
            path = str((block.get("input") or {}).get("file_path") or "")
            full = os.path.realpath(os.path.join(root, path))
            if not full.startswith(root + os.sep):
                continue
            relative = os.path.relpath(full, root).replace(os.sep, "/")
            if relative.startswith(CONTEXT[1:]) or relative == CONTEXT[0]:
                if relative not in seen:
                    seen.append(relative)
    return seen[:MAX_CONTEXT]


def parse_result(stdout: str) -> dict:
    """The agent's final JSON object. Unknown shapes become an error result, not a crash."""
    try:
        data = json.loads(stdout)
    except ValueError:
        streamed = [event for event in events_of(stdout) if event.get("type") == "result"]
        if streamed:
            return streamed[-1]
        return {"is_error": True, "subtype": "unreadable_output", "result": stdout[-MAX_MESSAGE:]}
    if isinstance(data, list):  # some versions print the whole event list; the result is the last event
        data = next((event for event in reversed(data) if isinstance(event, dict) and event.get("type") == "result"), {})
    return data if isinstance(data, dict) and data else {"is_error": True, "subtype": "unreadable_output", "result": ""}


def summarize(raw: dict, model: str) -> dict:
    """The fields later steps use, with known types."""
    subtype = str(raw.get("subtype") or "")
    failed = bool(raw.get("is_error")) or subtype.startswith("error") or subtype in ("unreadable_output", "timeout") or subtype.startswith("exit_")
    return {
        "model": model,
        "ok": not failed,
        "stopped": f"the agent stopped with {subtype or 'an error'}" if failed else "",
        "num_turns": int(raw.get("num_turns") or 0),
        "duration_ms": int(raw.get("duration_ms") or 0),
        "total_cost_usd": round(float(raw.get("total_cost_usd") or 0), 4),
        "usage": usage.from_cli(raw, model) if usage.reported(raw) else None,
        "result": str(raw.get("result") or "")[:MAX_MESSAGE],
    }


def run_agent(command: list[str], prompt: str, timeout: int, workdir: str | None = None) -> dict:
    try:
        completed = subprocess.run(command, input=prompt, capture_output=True, text=True, timeout=timeout, check=False, cwd=workdir)
    except subprocess.TimeoutExpired:
        return {"is_error": True, "subtype": "timeout", "result": f"the agent did not finish within {timeout} seconds"}
    result = parse_result(completed.stdout)
    result["_context_read"] = context_read(events_of(completed.stdout), workdir or os.getcwd())
    if completed.returncode != 0 and not result.get("subtype"):
        result.update({"is_error": True, "subtype": f"exit_{completed.returncode}",
                       "result": result.get("result") or completed.stderr[-MAX_MESSAGE:]})
    return result


def one_line(text: str) -> str:
    """Safe as a workflow output value or a log line: one line, no workflow commands."""
    return " ".join(str(text).split()).replace("::", ": :")[:500]


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--prompt", type=Path, required=True)
    parser.add_argument("--result-out", type=Path, required=True)
    parser.add_argument("--model", default="claude-sonnet-5-5")
    parser.add_argument("--max-turns", type=int, default=40)
    parser.add_argument("--budget", type=float, default=1.00, help="US dollars for this attempt")
    parser.add_argument("--timeout", type=int, default=1200, help="seconds")
    parser.add_argument("--read-only", action="store_true", help="planning: read and search tools only")
    parser.add_argument("--workdir", help="the checkout the agent works in (default: the current directory)")
    parser.add_argument("--github-output", type=Path)
    parser.add_argument("--trace", action="store_true",
                        help="record which context files (CLAUDE.md, the skill, docs/product) the agent read")
    parser.add_argument("--local-login", action="store_true",
                        help="for a rehearsal on a developer's machine: use the logged-in Claude Code account")
    args = parser.parse_args(argv)

    if args.budget < 0.05:
        summary = {"model": args.model, "ok": False, "stopped": "the budget for this run was used up", "num_turns": 0,
                   "duration_ms": 0, "total_cost_usd": 0.0, "usage": None, "result": ""}
    elif not args.local_login and not any(os.environ.get(name) for name in CREDENTIALS):
        print("::error::no model credential in the environment (ANTHROPIC_API_KEY or CLAUDE_CODE_OAUTH_TOKEN)")
        summary = {"model": args.model, "ok": False, "stopped": "no model credential was configured", "num_turns": 0,
                   "duration_ms": 0, "total_cost_usd": 0.0, "usage": None, "result": ""}
    else:
        tools = READ_ONLY_TOOLS if args.read_only else TOOLS
        raw = run_agent(claude_command(args.model, args.max_turns, args.budget, tools, args.trace), args.prompt.read_text(),
                        args.timeout, args.workdir)
        summary = summarize(raw, args.model)
        if args.trace:
            summary["context_read"] = raw.get("_context_read", [])

    args.result_out.write_text(json.dumps(summary, indent=2) + "\n")
    print(f"turns: {summary['num_turns']}, cost: ${summary['total_cost_usd']:.2f}, ok: {summary['ok']}"
          f"{'; ' + one_line(summary['stopped']) if summary['stopped'] else ''}")
    if summary["usage"]:
        print(usage.line(summary["usage"]))
    if args.github_output:
        with args.github_output.open("a") as output:
            output.write(f"ok={'true' if summary['ok'] else 'false'}\n")
            output.write(f"cost={summary['total_cost_usd']:.4f}\n")
            output.write(f"reason={one_line(summary['stopped'])}\n")
            if summary["usage"]:
                output.write(f"usage={usage.compact(summary['usage'])}\n")
    return 0 if summary["ok"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
