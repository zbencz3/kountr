#!/usr/bin/env python3
"""The pipeline's numbers, built from the ledger of agent runs and the agent's pull requests.

Shares come with a 95% interval (Wilson), because with a handful of runs a single percentage says more
than the data does. Nothing is left out to make a number look better: a failed run's cost counts towards
the cost per merged change, and every reason a run ended without a pull request is listed by name.
"""
from __future__ import annotations

import math
import re
from datetime import datetime
from statistics import median

import ledger

BRANCH = re.compile(r"agent/issue-([1-9][0-9]{0,8})")


def when(text: str | None) -> datetime | None:
    try:
        return datetime.fromisoformat(str(text).replace("Z", "+00:00")) if text else None
    except ValueError:
        return None


def share(k: int, n: int) -> dict:
    """k of n, with a 95% Wilson interval. No interval when there is nothing to divide."""
    if n <= 0:
        return {"k": k, "n": n, "rate": None, "low": None, "high": None}
    z = 1.96
    p = k / n
    centre = (p + z * z / (2 * n)) / (1 + z * z / n)
    spread = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return {"k": k, "n": n, "rate": round(p, 3), "low": round(max(0.0, centre - spread), 3), "high": round(min(1.0, centre + spread), 3)}


def agent_pulls(pulls: list[dict], repo: str) -> dict[int, dict]:
    """The agent's pull requests in this repository, by issue number."""
    found = {}
    for pull in pulls:
        head = pull.get("head") or {}
        match = BRANCH.fullmatch(str(head.get("ref", "")))
        if match and (head.get("repo") or {}).get("full_name") == repo:
            found[int(match.group(1))] = {"number": pull.get("number"), "created": pull.get("created_at"),
                                          "merged": pull.get("merged_at"), "closed": pull.get("closed_at")}
    return found


def hours(start: str | None, end: str | None) -> float | None:
    a, b = when(start), when(end)
    return round((b - a).total_seconds() / 3600, 1) if a and b and b >= a else None


def caching(runs: list[dict]) -> dict:
    """Tokens, cache reads and model time over the runs whose line has a usage block. Earlier lines have none
    and are left out, not counted as zero: `runs` says how many the figures cover."""
    measured = [run["usage"] for run in runs if isinstance(run.get("usage"), dict)]
    prompt = sum(int(u.get(key) or 0) for u in measured for key in ("input_tokens", "cache_read_tokens", "cache_write_tokens"))
    read = sum(int(u.get("cache_read_tokens") or 0) for u in measured)
    savings = [float(u["saved_usd"]) for u in measured if isinstance(u.get("saved_usd"), (int, float))]
    seconds = [int(u.get("api_ms") or 0) / 1000 for u in measured if u.get("api_ms")]
    return {
        "runs": len(measured),
        "prompt_tokens": prompt,
        "output_tokens": sum(int(u.get("output_tokens") or 0) for u in measured),
        "read_share": round(read / prompt, 3) if prompt else None,
        "saved_usd": round(sum(savings), 2) if savings else None,
        "model_seconds_median": round(median(seconds), 1) if seconds else None,
    }


def per_merged(runs: list[dict], merged: dict[int, dict]) -> list[dict]:
    """What each merged pull request cost: every run for its issue, the ones that ended without a pull request
    included, because those are part of the price of getting the change in."""
    rows = []
    for issue, pull in sorted(merged.items(), key=lambda item: item[1].get("number") or 0):
        mine = [run for run in runs if run.get("issue") == issue]
        wasted = sum(float(run.get("cost_usd") or 0) for run in mine if run.get("outcome") != "pull-request")
        rows.append({"pull": pull.get("number"), "issue": issue, "runs": len(mine),
                     "spend": round(sum(float(run.get("cost_usd") or 0) for run in mine), 4),
                     "spend_without_pull": round(wasted, 4)})
    return rows


def build(lines: list[dict], pulls: dict[int, dict]) -> dict:
    runs = sorted(lines, key=lambda item: str(item.get("started", "")))
    reasons: dict[str, int] = {}
    for run in runs:
        if run.get("outcome") != "pull-request":
            code = run.get("reason") if run.get("reason") in ledger.LABELS else "other"
            reasons[code] = reasons.get(code, 0) + 1
    checked = [run for run in runs if run.get("first_pass") in (True, False)]
    merged = {issue: pull for issue, pull in pulls.items() if pull.get("merged")}
    closed = {issue: pull for issue, pull in pulls.items() if pull.get("closed") and not pull.get("merged")}
    spend = round(sum(float(run.get("cost_usd") or 0) for run in runs), 2)
    first_run = {}
    for run in runs:
        first_run.setdefault(run["issue"], run.get("started"))
    to_pull = [h for issue, pull in pulls.items() if (h := hours(first_run.get(issue), pull.get("created"))) is not None]
    to_merge = [h for pull in merged.values() if (h := hours(pull.get("created"), pull.get("merged"))) is not None]
    weeks: dict[str, dict] = {}
    for run in runs:
        moment = when(run.get("started"))
        if moment:
            year, week, _ = moment.isocalendar()
            entry = weeks.setdefault(f"{year}-W{week:02d}", {"runs": 0, "pulls": 0, "spend": 0.0})
            entry["runs"] += 1
            entry["pulls"] += run.get("outcome") == "pull-request"
            entry["spend"] = round(entry["spend"] + float(run.get("cost_usd") or 0), 2)
    return {
        "runs": len(runs),
        "since": runs[0].get("started") if runs else None,
        "first_pass": share(sum(1 for run in checked if run["first_pass"]), len(checked)),
        "pulls": {"opened": len(pulls), "merged": len(merged), "closed": len(closed), "open": len(pulls) - len(merged) - len(closed)},
        "acceptance": share(len(merged), len(merged) + len(closed)),
        "spend": {"total": spend, "per_merged": round(spend / len(merged), 2) if merged else None},
        "per_merged_pull": per_merged(runs, merged),
        "caching": caching(runs),
        "hours": {"first_run_to_pull": round(median(to_pull), 1) if to_pull else None,
                  "pull_to_merge": round(median(to_merge), 1) if to_merge else None},
        "revisions": sum(1 for run in runs if run.get("revision")),
        "without_pull": [{"code": code, "label": ledger.LABELS[code], "count": count}
                         for code, count in sorted(reasons.items(), key=lambda item: (-item[1], item[0]))],
        "weeks": [{"week": week, **values} for week, values in sorted(weeks.items())],
        "recent": [{"issue": run["issue"], "started": run.get("started"), "outcome": run.get("outcome"),
                    "label": ledger.LABELS.get(run.get("reason"), ledger.LABELS["other"]), "attempts": run.get("attempts"),
                    "cost_usd": run.get("cost_usd"), "revision": bool(run.get("revision"))} for run in reversed(runs[-10:])],
    }
