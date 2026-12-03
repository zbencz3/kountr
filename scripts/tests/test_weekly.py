"""The weekly report says what the numbers say, recommends by fixed rules, and is posted once a week."""
import json
import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "pipeline"))
import weekly  # noqa: E402

WORKFLOWS = ROOT / ".github" / "workflows"
NOW = datetime(2026, 12, 7, 7, 7, tzinfo=timezone.utc)  # a Monday


def run(issue, started, outcome="pull-request", reason="pull-request", first=True, cost=0.04):
    return {"v": 1, "run": issue * 10, "issue": issue, "started": started, "outcome": outcome, "reason": reason,
            "first_pass": first, "cost_usd": cost, "attempts": 1}


def pull(number, created, merged=None, closed=None):
    return {"number": number, "created": created, "merged": merged, "closed": closed or merged}


class ReportTests(unittest.TestCase):
    def test_a_monday_report_covers_last_week_and_counts_what_happened(self):
        lines = [run(17, "2026-12-02T09:20:25Z"), run(36, "2026-12-02T14:39:04Z", "no-pull-request", "check-did-not-finish", False, 0.17),
                 run(5, "2026-11-20T10:00:00Z")]  # the week before: left out
        pulls = {17: pull(22, "2026-12-02T09:31:36Z", "2026-12-02T12:12:20Z"), 36: pull(45, "2026-12-02T15:21:24Z")}
        week, body = weekly.report(lines, pulls, NOW)
        self.assertEqual(week, "2026-W49")
        self.assertTrue(body.startswith("<!-- kountr:weekly 2026-W49 -->"))
        for row in ("| Agent runs | 2 |", "| Pull requests opened | 2 |", "| Pull requests merged | 1 |", "| Model spend | $0.21 |",
                    "| Waiting for review now | #45 |", "| First attempt passed | 1 of 2 (50%, 95% interval 10%–90%) |"):
            self.assertIn(row, body)
        self.assertIn("1 × the check job never finished", body)
        self.assertIn("| Spent on runs without a pull request | $0.17 (81%) |", body)
        self.assertIn("| Prompt read from cache | not recorded |", body)

    def test_cache_figures_say_how_many_runs_they_cover(self):
        used = {"input_tokens": 6, "cache_read_tokens": 17581, "cache_write_tokens": 7650, "output_tokens": 590,
                "api_ms": 7677, "saved_usd": 0.018104}
        lines = [{**run(17, "2026-12-03T09:00:00Z"), "usage": used}, run(18, "2026-12-03T10:00:00Z")]
        body = weekly.report(lines, {}, NOW)[1]
        self.assertIn("| Prompt read from cache | 70%, saved $0.02 (1 of 2 runs recorded usage) |", body)
        writes_only = [{**run(17, "2026-12-03T09:00:00Z"), "usage": {**used, "cache_read_tokens": 0, "saved_usd": -0.01}}]
        self.assertIn("0%, cost $0.01 more than no cache (1 of 1 runs recorded usage)", weekly.report(writes_only, {}, NOW)[1])
        self.assertIn("| Prompt read from cache | no runs |", weekly.report([], {}, NOW)[1])

    def test_the_recommendation_is_the_first_rule_that_applies(self):
        quiet, _ = weekly.report([], {}, NOW)
        self.assertIn("No agent runs this week", weekly.report([], {}, NOW)[1])
        faults = [run(1, "2026-12-03T10:00:00Z", "no-pull-request", "publish-failed"), run(2, "2026-12-03T11:00:00Z", "no-pull-request", "build-or-tests-failed", False)]
        self.assertIn("pipeline or GitHub reasons", weekly.report(faults, {}, NOW)[1])
        waiting = {n: pull(n + 100, "2026-12-03T10:00:00Z") for n in (1, 2, 3)}
        self.assertIn("The bottleneck is review", weekly.report([run(1, "2026-12-03T10:00:00Z")], waiting, NOW)[1])
        poor = [run(n, "2026-12-04T10:00:00Z", "no-pull-request", "build-or-tests-failed", False) for n in range(1, 5)] + [run(9, "2026-12-04T11:00:00Z")]
        self.assertIn("Only 1 of 5 first attempts built and passed", weekly.report(poor, {}, NOW)[1])
        self.assertIn("too few to change course on", weekly.report([run(1, "2026-12-03T10:00:00Z")], {}, NOW)[1])
        good = [run(n, "2026-12-04T10:00:00Z") for n in range(1, 6)]
        self.assertIn("Nothing stands out", weekly.report(good, {}, NOW)[1])

    def test_a_mid_week_report_is_labelled_with_the_week_it_ends_in(self):
        self.assertEqual(weekly.report([], {}, datetime(2026, 12, 3, 7, 0, tzinfo=timezone.utc))[0], "2026-W49")

    def test_every_pipeline_fault_is_a_code_the_ledger_knows(self):
        import ledger
        self.assertLessEqual(weekly.PIPELINE_FAULTS, set(ledger.LABELS))


class WorkflowTests(unittest.TestCase):
    TEXT = (WORKFLOWS / "weekly.yml").read_text()

    def test_it_builds_read_only_and_posts_without_a_secret(self):
        build = self.TEXT[self.TEXT.index("\n  build:\n"):self.TEXT.index("\n  post:\n")]
        post = self.TEXT[self.TEXT.index("\n  post:\n"):]
        self.assertNotIn(": write", build)
        self.assertIn("issues: write", post)
        self.assertNotIn("secrets.", self.TEXT)
        self.assertIn("python3 -I scripts/pipeline/weekly.py", build)

    def test_it_posts_once_per_week_and_closes_only_its_own_earlier_reports(self):
        self.assertIn('[[ "$WEEK" =~ ^[0-9]{4}-W[0-9]{2}$ ]]', self.TEXT)
        self.assertIn("labels=weekly-report&state=all&creator=github-actions%5Bbot%5D", self.TEXT)
        self.assertIn('startswith($marker)', self.TEXT)
        self.assertIn('-f "labels[]=weekly-report"', self.TEXT)
        names = {label["name"] for label in json.loads((ROOT / "scripts" / "pipeline" / "labels.json").read_text())}
        self.assertIn("weekly-report", names)


if __name__ == "__main__":
    unittest.main()
