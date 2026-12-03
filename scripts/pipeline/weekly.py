#!/usr/bin/env python3
"""The weekly pipeline report: what the agent shipped, what failed and why, the cost, and one recommendation.

    python3 scripts/pipeline/weekly.py --ledger runs.jsonl --pulls pulls.json --repo o/r --out report.md \
        [--now 2026-12-07T07:00:00Z] [--github-output "$GITHUB_OUTPUT"]

Built from the ledger of agent runs and the agent's pull requests, by fixed rules: no model writes any of it,
so it costs nothing and says only what the numbers say. The recommendation is the first rule that applies,
in order of what to fix first: the pipeline's own faults, then review piling up, then the agent's first-pass
rate. With few runs it says so instead of inventing a trend.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ledger  # noqa: E402
import metrics  # noqa: E402

# Ways a run can end without a pull request that are the pipeline's fault or GitHub's, not the agent's.
PIPELINE_FAULTS = {"no-credential", "publish-failed", "checks-could-not-run", "check-did-not-finish", "patch-mismatch"}
MIN_FOR_A_RATE = 4


def week_of(moment: datetime) -> str:
    year, week, _ = moment.isocalendar()
    return f"{year}-W{week:02d}"


def cache_line(cache: dict, runs: int) -> str:
    """The cache figures, and how many of the week's runs they cover: a run without usage is not a zero."""
    if not cache["runs"]:
        return "not recorded" if runs else "no runs"
    saved = cache["saved_usd"]
    parts = [f"{cache['read_share']:.0%}" if cache["read_share"] is not None else "no prompt tokens"]
    if saved is not None:
        parts.append(f"saved ${saved:.2f}" if saved >= 0 else f"cost ${-saved:.2f} more than no cache")
    return ", ".join(parts) + f" ({cache['runs']} of {runs} runs recorded usage)"


def report(lines: list[dict], pulls: dict[int, dict], now: datetime) -> tuple[str, str]:
    """(ISO week, Markdown). The week is the seven days before `now`."""
    start = now - timedelta(days=7)
    week = week_of(now - timedelta(days=1))  # the week of the last day covered: on a Monday, last week
    runs = [run for run in lines if (moment := metrics.when(run.get("started"))) and start <= moment < now]
    opened = [issue for issue, pull in pulls.items() if (moment := metrics.when(pull.get("created"))) and start <= moment < now]
    merged = [issue for issue, pull in pulls.items() if (moment := metrics.when(pull.get("merged"))) and start <= moment < now]
    waiting = sorted(pull["number"] for pull in pulls.values() if not pull.get("merged") and not pull.get("closed") and pull.get("number"))
    misses: dict[str, int] = {}
    for run in runs:
        if run.get("outcome") != "pull-request":
            code = run.get("reason") if run.get("reason") in ledger.LABELS else "other"
            misses[code] = misses.get(code, 0) + 1
    checked = [run for run in runs if run.get("first_pass") in (True, False)]
    first = metrics.share(sum(1 for run in checked if run["first_pass"]), len(checked))
    spend = round(sum(float(run.get("cost_usd") or 0) for run in runs), 2)
    lost = round(sum(float(run.get("cost_usd") or 0) for run in runs if run.get("outcome") != "pull-request"), 2)
    cache = metrics.caching(runs)

    faults = sum(count for code, count in misses.items() if code in PIPELINE_FAULTS)
    agent_misses = sum(misses.values()) - faults
    if not runs:
        advice = "No agent runs this week. Nothing to change course on."
    elif faults and faults >= agent_misses:
        advice = (f"{faults} of {sum(misses.values())} runs without a pull request failed for pipeline or GitHub reasons, "
                  "not the agent's. Fix those first: until they are gone, the agent's own numbers are not readable.")
    elif len(waiting) >= 3:
        advice = (f"{len(waiting)} agent pull requests are waiting for review. The bottleneck is review, not the agent: "
                  "review before approving more issues.")
    elif first["n"] >= MIN_FOR_A_RATE and first["rate"] < 0.5:
        advice = (f"Only {first['k']} of {first['n']} first attempts built and passed the tests. Look at what the failing "
                  "issues have in common before approving more of that kind.")
    elif first["n"] < MIN_FOR_A_RATE:
        advice = f"Only {len(runs)} run(s): too few to change course on. Keep going and read next week's numbers."
    else:
        advice = "Nothing stands out. Keep the current mix of issues."

    rate = (f"{first['k']} of {first['n']} ({first['rate']:.0%}, 95% interval {first['low']:.0%}–{first['high']:.0%})"
            if first["n"] else "no run reached the checks")
    body = [
        f"<!-- kountr:weekly {week} -->",
        f"Seven days to {now.strftime('%Y-%m-%d %H:%M')} UTC, from the pipeline's ledger of agent runs.",
        "",
        "| | |",
        "|---|---|",
        f"| Agent runs | {len(runs)} |",
        f"| Pull requests opened | {len(opened)} |",
        f"| Pull requests merged | {len(merged)} |",
        f"| First attempt passed | {rate} |",
        f"| Model spend | ${spend:.2f} |",
        f"| Spent on runs without a pull request | ${lost:.2f}{f' ({lost / spend:.0%})' if spend else ''} |",
        f"| Prompt read from cache | {cache_line(cache, len(runs))} |",
        f"| Waiting for review now | {', '.join(f'#{n}' for n in waiting) or 'none'} |",
        "",
        "**Runs without a pull request:** " + ("none" if not misses else "; ".join(
            f"{count} × {ledger.LABELS[code]}" for code, count in sorted(misses.items(), key=lambda item: (-item[1], item[0])))),
        "",
        f"**Recommendation:** {advice}",
        "",
        "<sub>Written by fixed rules from the numbers, not by a model. [Live pipeline status](https://zbencz3.github.io/kountr/)</sub>",
    ]
    return week, "\n".join(body) + "\n"


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--ledger", type=Path, required=True)
    parser.add_argument("--pulls", type=Path, required=True, help="the repository's pull requests, as the API lists them")
    parser.add_argument("--repo", required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--now", default="")
    parser.add_argument("--github-output", type=Path)
    args = parser.parse_args(argv)
    now = metrics.when(args.now) if args.now else datetime.now(timezone.utc)
    lines = ledger.read(args.ledger.read_text()) if args.ledger.exists() else []
    pulls = metrics.agent_pulls(json.loads(args.pulls.read_text()) if args.pulls.exists() else [], args.repo)
    week, body = report(lines, pulls, now)
    args.out.write_text(body)
    print(f"report for {week}: {len(body)} characters")
    if args.github_output:
        with args.github_output.open("a") as handle:
            handle.write(f"week={week}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
