#!/usr/bin/env python3
"""Write the status file the live pipeline page reads.

    python3 scripts/pipeline/site_status.py --repo o/r --out status.json [--github-output "$GITHUB_OUTPUT"]

The page used to ask the GitHub API from the visitor's browser. GitHub allows 60 anonymous requests an
hour per address, so a visitor behind a busy shared address saw no live status at all. Now a workflow
asks once, with its own token, and publishes the answer next to the page.

The file holds only what the page draws: run and job names and states, issue numbers, titles and labels.
Issue titles are written by strangers; they are cleaned here and the page inserts them as text, never
as HTML.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import agent_queue  # noqa: E402
import ledger  # noqa: E402
import metrics  # noqa: E402
import sanitize  # noqa: E402

AGENT_FILE = ".github/workflows/gate-a.yml"
RELEASE_NAME = "Release"
RELEASE_TAG = re.compile(r"^refs/tags/(v\d+(?:\.\d+){1,2}-build(\d{8}))$")  # as written by the release workflow
# What a tester can notice. A change to the pipeline, the docs or the tests gives testers nothing new.
APP_PATHS = ("Kount/", "KountWidget/", "Shared/", "project.yml")
OWN_FILE = ".github/workflows/pages.yml"  # this workflow's own runs say nothing about the pipeline
ACTIVE = ("queued", "in_progress", "requested", "pending")
RUN_FIELDS = ("id", "name", "display_title", "path", "status", "conclusion", "run_started_at", "created_at", "html_url", "head_branch", "event")


def trim_run(run: dict) -> dict:
    return {field: run.get(field) for field in RUN_FIELDS}


def trim_job(job: dict) -> dict:
    # The page only asks whether a job ran any step at all, so the steps are kept as a count.
    return {"name": job.get("name"), "status": job.get("status"), "conclusion": job.get("conclusion"),
            "steps": [{} for _ in job.get("steps") or []]}


def trim_issue(issue: dict) -> dict:
    trimmed = {
        "number": issue.get("number"),
        "title": sanitize.clean_title(issue.get("title")),
        "html_url": issue.get("html_url"),
        "labels": [{"name": label.get("name")} for label in issue.get("labels") or []],
    }
    if issue.get("pull_request"):
        trimmed["pull_request"] = {}
    return trimmed


def started(run: dict) -> str:
    return run.get("run_started_at") or run.get("created_at") or ""


def agent_run_to_show(runs: list[dict]) -> dict | None:
    """The agent run whose jobs the page shows: the oldest one still going, else the newest that did something.

    Several can be going at once: one does the work, and each later approval starts a short run that
    finds its issue is not at the front of the queue and ends. The page makes the same choice
    (agentRunToShow in site/state.js).
    """
    going = sorted((run for run in runs if run.get("path") == AGENT_FILE and run.get("status") != "completed"), key=started)
    return going[0] if going else newest(runs, lambda run: run.get("path") == AGENT_FILE)


def newest(runs: list[dict], belongs) -> dict | None:
    """The newest run that did something; a run whose jobs were all skipped is passed over, as on the page."""
    candidates = sorted((run for run in runs if belongs(run) and run.get("conclusion") != "skipped"), key=started, reverse=True)
    return candidates[0] if candidates else None


def in_flight(runs: list[dict]) -> bool:
    """Whether any pipeline run is moving. A run waiting for a person at a gate is not: it can wait for days."""
    return any(run.get("status") in ACTIVE and run.get("path") != OWN_FILE for run in runs)


def open_pulls(fetch) -> list[dict]:
    """Open pull requests: number, link and branch, so the page can send the owner straight to the one to review.

    The branch name is a stranger's text on a pull request from a fork. The page only compares it with
    `agent/issue-N`; it is cut to a sane length and never shown.
    """
    return [{"number": pull.get("number"), "html_url": pull.get("html_url"), "head": str((pull.get("head") or {}).get("ref", ""))[:120]}
            for pull in fetch("pulls?state=open&per_page=50")]


def unreleased(fetch) -> dict | None:
    """What main has that the newest released build does not: {"tag", "commits", "app_changed"}.

    None when nothing was ever released. `app_changed` says whether any of it is in the app itself.
    """
    tags = [match for ref in fetch("git/matching-refs/tags/v") if (match := RELEASE_TAG.match(ref.get("ref", "")))]
    if not tags:
        return None
    tag = max(tags, key=lambda match: int(match.group(2))).group(1)
    compared = fetch(f"compare/{tag}...main")
    files = [item.get("filename", "") for item in compared.get("files") or []]
    # GitHub lists at most 300 files; a comparison that long is treated as touching the app.
    app_changed = len(files) >= 300 or any(name.startswith(APP_PATHS) for name in files)
    return {"tag": tag, "commits": int(compared.get("ahead_by", 0)), "app_changed": app_changed}


def build(fetch, now: datetime) -> dict:
    """`fetch(path)` returns the parsed JSON of one GitHub API call."""
    runs = [run for run in fetch("actions/runs?per_page=40")["workflow_runs"] if run.get("path") != OWN_FILE]
    issues = fetch("issues?state=open&per_page=100")

    def queued(issue: dict) -> dict:
        """An issue that waits for the agent also says since when, so the page can show the queue in order."""
        if "pull_request" not in issue and any(label["name"] == agent_queue.QUEUED for label in issue["labels"]):
            issue["queued_at"] = agent_queue.joined_at(fetch(f"issues/{issue['number']}/events?per_page=100"))
        return issue

    def jobs_of(run: dict | None) -> list[dict]:
        return [trim_job(job) for job in fetch(f"actions/runs/{run['id']}/jobs?per_page=30")["jobs"]] if run else []

    return {
        "at": now.astimezone(timezone.utc).isoformat(timespec="seconds"),
        "runs": [trim_run(run) for run in runs],
        "releaseJobs": jobs_of(newest(runs, lambda run: run.get("name") == RELEASE_NAME)),
        "agentJobs": jobs_of(agent_run_to_show(runs)),
        "issues": [queued(trim_issue(issue)) for issue in issues],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--repo", required=True)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--github-output", type=Path)
    parser.add_argument("--ledger", type=Path, help="runs.jsonl from the pipeline-data branch, if it could be read")
    args = parser.parse_args()

    def fetch(path: str):
        result = subprocess.run(["gh", "api", f"repos/{args.repo}/{path}"], capture_output=True, text=True, check=False)
        if result.returncode != 0:
            raise SystemExit(f"::error::gh api {path} failed: {result.stderr.strip()}")
        return json.loads(result.stdout)

    status = build(fetch, datetime.now(timezone.utc))
    status["unreleased"] = unreleased(fetch)  # for the page's "ready to release" note
    status["pulls"] = open_pulls(fetch)
    lines = ledger.read(args.ledger.read_text()) if args.ledger and args.ledger.exists() else []
    status["metrics"] = metrics.build(lines, metrics.agent_pulls(fetch("pulls?state=all&per_page=100"), args.repo))
    args.out.write_text(json.dumps(status, separators=(",", ":")) + "\n")
    moving = in_flight(status["runs"])
    if args.github_output:
        with args.github_output.open("a") as handle:
            handle.write(f"in_flight={'true' if moving else 'false'}\n")
    print(f"{len(status['runs'])} runs, {len(status['issues'])} open issues and pull requests, in flight: {moving}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
