#!/usr/bin/env python3
"""Write the one-line record of an agent run for the pipeline's ledger.

    python3 scripts/pipeline/ledger.py --run 46849994123 --issue 17 --started 2026-12-02T09:20:25Z \
        --a1-result success --a1-passed true --a1-cost 0.04 --published true --pull 22 --out line.json

The ledger (`runs.jsonl` on the `pipeline-data` branch) is the pipeline's memory: one JSON line per agent
run that had its turn, appended by the run itself. The numbers on the live page (acceptance, first-pass
rate, cost per merged change, cycle time) are built from it, so they cover every run, not only the last.

A line holds numbers, dates and short codes, nothing else: every value here comes from the pipeline's own
job outputs, and none of them is free text. A reason the pipeline does not know becomes "other".

`usage` adds up what the model calls of the run used (planning and each attempt): tokens, cache reads and
writes, model time and what caching saved. It is null for a run that reported none, so a line written before
it existed, or by a run that never reached the model, does not count as a run that used nothing.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import usage  # noqa: E402

VERSION = 1
ISO = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z")
# GitHub's documented job results, plus "abandoned", which it reports for a called workflow whose job never
# got a machine. Any other plain word is recorded too: an unknown result must not lose the run's line.
RESULTS = re.compile(r"[a-z_]{0,20}")
NOT_FINISHED = {"cancelled", "abandoned"}
# The fixed sentences the workflows end a run with, and the code each one is recorded as.
REASONS = (
    ("the build or the unit tests failed", "build-or-tests-failed"),
    ("the checks could not run", "checks-could-not-run"),
    ("touches protected paths", "protected-paths"),
    ("did not apply to main", "patch-did-not-apply"),
    ("the check job did not finish", "check-did-not-finish"),
    ("the budget for this run was used up", "budget-used-up"),
    ("no model credential", "no-credential"),
    ("the agent stopped with", "agent-stopped"),
    ("finished without changing any file", "no-change"),
    ("is not the one the agent job produced", "patch-mismatch"),
)
LABELS = {
    "pull-request": "opened or updated a pull request",
    "build-or-tests-failed": "the build or the tests failed, twice",
    "checks-could-not-run": "the checks could not run (pipeline fault)",
    "protected-paths": "touched a protected area",
    "patch-did-not-apply": "the change no longer fitted main",
    "check-did-not-finish": "the check job never finished (often: no machine)",
    "budget-used-up": "ran out of budget",
    "no-credential": "no model credential (setup fault)",
    "agent-stopped": "the agent stopped with an error",
    "no-change": "the agent changed nothing",
    "patch-mismatch": "a hand-over did not match (pipeline fault)",
    "publish-failed": "passed its checks, but the pull request could not be opened (setup fault)",
    "other": "another reason",
}


def reason_code(text: str) -> str:
    text = (text or "").lower()
    return next((code for phrase, code in REASONS if phrase in text), "other")


def flag(value: str) -> bool | None:
    return {"true": True, "false": False}.get((value or "").strip().lower())


def money(value: str) -> float:
    try:
        amount = float(value or 0)
    except ValueError:
        return 0.0
    return round(amount, 4) if 0 <= amount < 100 else 0.0


def run_usage(*texts: str) -> dict | None:
    """The sum of the steps' usage records. None when no step reported one."""
    parts = [part for part in (usage.parse(text) for text in texts) if part]
    if not parts:
        return None
    total = {key: sum(part[key] for part in parts) for key in (*usage.TOKENS, "api_ms")}
    # A saving known for only some steps would read as the run's whole saving, so it is unknown instead.
    savings = [part["saved_usd"] for part in parts]
    total["saved_usd"] = None if None in savings else round(sum(savings), 4)
    return total


def line(args: argparse.Namespace) -> dict:
    for name in ("a1_result", "a2_result"):
        if not RESULTS.fullmatch(getattr(args, name)):
            raise SystemExit(f"::error::unexpected job result for {name}")
    if not ISO.fullmatch(args.started) or not ISO.fullmatch(args.ended):
        raise SystemExit("::error::times must look like 2026-12-02T09:20:25Z")
    second = args.a2_result not in ("", "skipped")
    published = flag(args.published) is True
    if published:
        reason = "pull-request"
    else:
        last = args.a2_reason if second else args.a1_reason
        passed = flag(args.a2_passed if second else args.a1_passed) is True
        reason = "publish-failed" if passed and not args.publish_reason else reason_code(last or args.publish_reason)
        if reason == "other" and (args.a2_result if second else args.a1_result) in NOT_FINISHED:
            reason = "check-did-not-finish"
    return {
        "v": VERSION,
        "run": int(args.run),
        "issue": int(args.issue),
        "started": args.started,
        "ended": args.ended,
        "attempts": 2 if second else 1,
        "first_pass": flag(args.a1_passed),
        "outcome": "pull-request" if published else "no-pull-request",
        "reason": reason,
        "cost_usd": round(money(args.plan_cost) + money(args.a1_cost) + money(args.a2_cost), 4),
        "pull": int(args.pull) if published and str(args.pull).isdigit() and int(args.pull) > 0 else None,
        "revision": flag(args.revision) is True,
        "usage": run_usage(args.plan_usage, args.a1_usage, args.a2_usage),
    }


def read(text: str) -> list[dict]:
    """The ledger's lines that are well formed. A broken line is skipped, not fatal."""
    lines = []
    for raw in (text or "").splitlines():
        try:
            item = json.loads(raw)
        except ValueError:
            continue
        if isinstance(item, dict) and item.get("v") == VERSION and type(item.get("issue")) is int and type(item.get("run")) is int:
            lines.append(item)
    return lines


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--run", type=int, required=True)
    parser.add_argument("--issue", type=int, required=True)
    parser.add_argument("--started", required=True)
    parser.add_argument("--ended", default=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"))
    parser.add_argument("--plan-cost", default="")
    parser.add_argument("--plan-usage", default="")
    for attempt in ("a1", "a2"):
        parser.add_argument(f"--{attempt}-result", default="")
        parser.add_argument(f"--{attempt}-passed", default="")
        parser.add_argument(f"--{attempt}-reason", default="")
        parser.add_argument(f"--{attempt}-cost", default="")
        parser.add_argument(f"--{attempt}-usage", default="")
    parser.add_argument("--published", default="")
    parser.add_argument("--publish-reason", default="")
    parser.add_argument("--pull", default="")
    parser.add_argument("--revision", default="")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    record = line(args)
    args.out.write_text(json.dumps(record, sort_keys=True, separators=(",", ":")) + "\n")
    print(f"issue #{record['issue']}: {record['reason']}, {record['attempts']} attempt(s), ${record['cost_usd']:.2f}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
