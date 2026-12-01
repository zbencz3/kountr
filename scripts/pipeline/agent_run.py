#!/usr/bin/env python3
"""Run the coding agent on one task, check its work, and let it fix what the checks find.

    python3 scripts/pipeline/agent_run.py --prompt prompt.md --run-out run.json

One round is: the agent edits files, then the build and unit tests run. If they fail and rounds and
budget remain, the agent is told what failed and continues the same session.

How the credential is kept away from code the agent wrote:
  - The agent has file tools only (read, search, edit, write). It has no shell, no web access and no
    MCP servers, so it cannot run anything or reach anything but the model API.
  - The checks build and run the agent's code, so they run in a child process whose environment has
    the model credentials removed.

Exit status: 0 when the last checks passed, 1 otherwise. `run.json` is written either way.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

# The agent's whole toolbox. Anything not listed here does not exist in its session.
TOOLS = ("Read", "Glob", "Grep", "Edit", "Write")
# Named again as denied, in case a future version adds a tool under a new default.
DANGEROUS_TOOLS = ("Bash", "BashOutput", "KillShell", "NotebookEdit", "Task", "Agent", "WebSearch", "WebFetch",
                   "Read", "Write", "Edit", "Glob", "Grep")
CREDENTIALS = ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "CLAUDE_CODE_OAUTH_TOKEN")
MAX_FEEDBACK = 3000


def denied(allowed: tuple[str, ...]) -> str:
    return ",".join(tool for tool in DANGEROUS_TOOLS if tool not in allowed)


def claude_command(model: str, max_turns: int, budget_left: float, resume: str | None) -> list[str]:
    """The exact command line. The prompt goes in on standard input, never on the command line."""
    command = [
        "claude", "-p",
        "--tools", ",".join(TOOLS),
        "--allowedTools", ",".join(TOOLS),
        "--disallowedTools", denied(TOOLS),
        "--strict-mcp-config",
        "--permission-mode", "dontAsk",
        "--setting-sources", "project",
        "--model", model,
        "--max-turns", str(max_turns),
        "--max-budget-usd", f"{budget_left:.2f}",
        "--output-format", "json",
    ]
    if resume:
        command.extend(["--resume", resume])
    return command


def without_credentials(environment: dict[str, str]) -> dict[str, str]:
    return {key: value for key, value in environment.items() if key not in CREDENTIALS}


def parse_result(stdout: str) -> dict:
    """The agent's final JSON object. Unknown shapes become an error result, not a crash."""
    try:
        data = json.loads(stdout)
    except ValueError:
        return {"is_error": True, "subtype": "unreadable_output", "result": stdout[-MAX_FEEDBACK:]}
    if isinstance(data, list):  # some versions print the whole event list; the result is the last event
        data = next((event for event in reversed(data) if isinstance(event, dict) and event.get("type") == "result"), {})
    return data if isinstance(data, dict) else {"is_error": True, "subtype": "unreadable_output", "result": ""}


def feedback(checks: list[dict]) -> str:
    failed = [check for check in checks if not check.get("passed")]
    lines = ["The checks ran on your changes and did not pass. Fix the cause. Do not edit or delete a test to make it pass.", ""]
    for check in failed:
        lines.append(f"FAILED: {check.get('name', 'check')}")
        lines.append(str(check.get("detail", ""))[:MAX_FEEDBACK])
    return "\n".join(lines)


def run_agent(command: list[str], prompt: str, timeout: int) -> dict:
    try:
        completed = subprocess.run(command, input=prompt, capture_output=True, text=True, timeout=timeout, check=False)
    except subprocess.TimeoutExpired:
        return {"is_error": True, "subtype": "timeout", "result": f"the agent did not finish within {timeout} seconds"}
    result = parse_result(completed.stdout)
    if completed.returncode != 0 and not result.get("subtype"):
        result.update({"is_error": True, "subtype": f"exit_{completed.returncode}",
                       "result": result.get("result") or completed.stderr[-MAX_FEEDBACK:]})
    return result


def run_checks(verify: list[str], checks_file: Path, timeout: int) -> list[dict]:
    """Build and test the agent's work, without the model credentials in the environment."""
    checks_file.unlink(missing_ok=True)
    try:
        completed = subprocess.run([*verify, "--json", str(checks_file)], env=without_credentials(dict(os.environ)),
                                   capture_output=True, text=True, timeout=timeout, check=False)
    except subprocess.TimeoutExpired:
        return [broken(f"the checks did not finish within {timeout} seconds")]
    try:
        checks = json.loads(checks_file.read_text())
    except (OSError, ValueError):
        output = (completed.stderr or completed.stdout).strip()[-MAX_FEEDBACK:]
        return [broken(f"the check script exited {completed.returncode} without a result: {output}")]
    return checks if isinstance(checks, list) and checks else [broken("the check script reported no checks")]


def broken(detail: str) -> dict:
    """The checks themselves could not run. That is the pipeline's fault, not something the agent can fix."""
    return {"name": "Checks could not run", "passed": False, "detail": detail, "infrastructure": True}


def orchestrate(prompt: str, *, model: str, max_rounds: int, max_turns: int, budget: float,
                agent=run_agent, checks=run_checks, verify: list[str], checks_file: Path,
                agent_timeout: int = 900, checks_timeout: int = 1200) -> dict:
    """The rounds loop. `agent` and `checks` are replaceable so the loop can be tested without either."""
    totals = {"model": model, "num_turns": 0, "duration_ms": 0, "total_cost_usd": 0.0, "rounds": 0, "result": ""}
    session, message, last_checks, stopped = None, prompt, [], ""
    for round_number in range(1, max_rounds + 1):
        remaining = budget - totals["total_cost_usd"]
        if remaining < 0.05:
            stopped = f"the ${budget:.2f} budget was used up"
            break
        result = agent(claude_command(model, max_turns, remaining, session), message, agent_timeout)
        totals["rounds"] = round_number
        totals["num_turns"] += int(result.get("num_turns") or 0)
        totals["duration_ms"] += int(result.get("duration_ms") or 0)
        totals["total_cost_usd"] += float(result.get("total_cost_usd") or 0)
        totals["result"] = str(result.get("result") or totals["result"])
        session = result.get("session_id") or session
        subtype = str(result.get("subtype") or "")
        if result.get("is_error") or subtype.startswith("error"):
            stopped = f"the agent stopped with {subtype or 'an error'}"
            break
        last_checks = checks(verify, checks_file, checks_timeout)
        if all(check.get("passed") for check in last_checks):
            return {"agent": totals, "checks": last_checks, "passed": True, "stopped": ""}
        if any(check.get("infrastructure") for check in last_checks):
            # Asking the agent to fix a broken check script only spends money.
            stopped = "the checks could not run: " + "; ".join(str(c.get("detail", "")) for c in last_checks if c.get("infrastructure"))
            break
        if not session:
            stopped = "the checks failed and the session could not be continued"
            break
        message = feedback(last_checks)
        stopped = f"the checks still failed after {round_number} round{'s' if round_number > 1 else ''}"
    return {"agent": totals, "checks": last_checks, "passed": False, "stopped": stopped}


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--prompt", type=Path, required=True)
    parser.add_argument("--run-out", type=Path, required=True)
    parser.add_argument("--model", default="claude-sonnet-5-5")
    parser.add_argument("--max-rounds", type=int, default=3)
    parser.add_argument("--max-turns", type=int, default=40)
    parser.add_argument("--budget", type=float, default=1.00, help="US dollars for the whole run, all rounds")
    parser.add_argument("--verify", default="scripts/pipeline/verify.sh")
    parser.add_argument("--local-login", action="store_true",
                        help="for a rehearsal on a developer's machine: use the logged-in Claude Code account")
    args = parser.parse_args(argv)
    if not args.local_login and not any(os.environ.get(name) for name in CREDENTIALS):
        print("::error::no model credential in the environment (ANTHROPIC_API_KEY or CLAUDE_CODE_OAUTH_TOKEN)")
        return 1
    outcome = orchestrate(args.prompt.read_text(), model=args.model, max_rounds=args.max_rounds, max_turns=args.max_turns,
                          budget=args.budget, verify=[args.verify], checks_file=args.run_out.with_suffix(".checks.json"))
    args.run_out.write_text(json.dumps(outcome, indent=2) + "\n")
    agent = outcome["agent"]
    print(f"rounds: {agent['rounds']}, turns: {agent['num_turns']}, cost: ${agent['total_cost_usd']:.2f}, "
          f"passed: {outcome['passed']}{'; ' + outcome['stopped'] if outcome['stopped'] else ''}")
    return 0 if outcome["passed"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
