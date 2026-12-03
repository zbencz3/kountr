"""The ledger of agent runs, and the numbers the live page builds from it."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "pipeline"))
import ledger  # noqa: E402
import metrics  # noqa: E402

WORKFLOWS = ROOT / ".github" / "workflows"


def record(**changes):
    """One ledger line, made the way the workflow makes it: through the command line."""
    args = {"run": "46910467174", "issue": "36", "started": "2026-12-02T15:06:07Z", "ended": "2026-12-02T15:21:45Z",
            "a1-result": "success", "a1-passed": "true", "a1-cost": "0.13", "published": "true", "pull": "45"}
    args.update({key.replace("_", "-"): value for key, value in changes.items()})
    with tempfile.TemporaryDirectory() as folder:
        out = Path(folder) / "line.json"
        argv = [f"--{key}={value}" for key, value in args.items() if value is not None] + ["--out", str(out)]
        ledger.main(argv)
        return json.loads(out.read_text())


class LineTests(unittest.TestCase):
    def test_a_run_that_opened_a_pull_request(self):
        self.assertEqual(record(), {"v": 1, "run": 46910467174, "issue": 36, "started": "2026-12-02T15:06:07Z",
                                    "ended": "2026-12-02T15:21:45Z", "attempts": 1, "first_pass": True, "outcome": "pull-request",
                                    "reason": "pull-request", "cost_usd": 0.13, "pull": 45, "revision": False, "usage": None})

    def test_the_steps_usage_adds_up_and_only_numbers_get_in(self):
        plan = '{"input_tokens":6,"cache_read_tokens":17581,"cache_write_tokens":7650,"output_tokens":590,"api_ms":7677,"cost_usd":0.03827,"saved_usd":0.018104}'
        attempt = '{"input_tokens":4,"cache_read_tokens":90000,"cache_write_tokens":12000,"output_tokens":3000,"api_ms":60000,"cost_usd":0.15,"saved_usd":0.1}'
        line = record(plan_usage=plan, a1_usage=attempt)
        self.assertEqual(line["usage"], {"input_tokens": 10, "cache_read_tokens": 107581, "cache_write_tokens": 19650,
                                         "output_tokens": 3590, "api_ms": 67677, "saved_usd": 0.1181})
        hostile = '{"input_tokens":"$(curl x)","cache_read_tokens":true,"output_tokens":1e30,"api_ms":-4,"saved_usd":"lots","note":"hi"}'
        self.assertIsNone(record(a1_usage=hostile)["usage"])
        mixed = '{"input_tokens":"x","output_tokens":40,"saved_usd":"lots"}'
        self.assertEqual(record(a1_usage=mixed)["usage"], {"input_tokens": 0, "cache_read_tokens": 0, "cache_write_tokens": 0,
                                                           "output_tokens": 40, "api_ms": 0, "saved_usd": None})
        never_ran = '{"input_tokens":0,"cache_read_tokens":0,"cache_write_tokens":0,"output_tokens":0,"api_ms":0,"cost_usd":0,"saved_usd":null}'
        for nothing in ("", "not json", "[]", "{}", '"text"', never_ran, '{"input_tokens": Infinity}'):
            self.assertIsNone(record(a1_usage=nothing)["usage"], nothing)

    def test_every_fixed_reason_becomes_its_code(self):
        sentences = {
            "the build or the unit tests failed on the agent's changes": "build-or-tests-failed",
            "the checks could not run (see the run log); this is the pipeline's fault, not the agent's": "checks-could-not-run",
            "the change touches protected paths or breaks a limit (see the run log)": "protected-paths",
            "the agent's patch did not apply to main": "patch-did-not-apply",
            "the check job did not finish": "check-did-not-finish",
            "the budget for this run was used up": "budget-used-up",
            "no model credential was configured": "no-credential",
            "the agent stopped with error_max_turns": "agent-stopped",
            "the agent finished without changing any file": "no-change",
            "the patch is not the one the agent job produced": "patch-mismatch",
            "something nobody wrote down": "other",
        }
        for sentence, code in sentences.items():
            line = record(a1_result="failure", a1_passed="false", a1_reason=sentence, published="false", pull="")
            self.assertEqual((line["reason"], line["outcome"], line["pull"]), (code, "no-pull-request", None), sentence)
            self.assertIn(code, ledger.LABELS)

    def test_the_second_attempt_s_reason_wins_and_costs_add_up(self):
        """Issue 36, run 46905061838: the first build failed, the second check never got a machine."""
        line = record(run="46905061838", a1_result="failure", a1_passed="false", a1_cost="0.13",
                      a1_reason="the build or the unit tests failed on the agent's changes",
                      a2_result="cancelled", a2_cost="0.04", published="false", pull="", plan_cost="0.01")
        self.assertEqual((line["attempts"], line["first_pass"], line["reason"], line["cost_usd"]), (2, False, "check-did-not-finish", 0.18))

    def test_an_attempt_github_calls_abandoned_is_a_check_that_never_finished(self):
        """Run 46953399423: the check job never got a machine, GitHub reported the attempt as "abandoned",
        and the ledger step refused the value, so the run was never recorded."""
        line = record(run="46953399423", issue="37", a1_result="abandoned", a1_passed="", published="", pull="")
        self.assertEqual((line["outcome"], line["reason"], line["first_pass"]), ("no-pull-request", "check-did-not-finish", None))
        self.assertEqual(record(a1_result="timed_out", a1_passed="", published="", pull="")["reason"], "other")

    def test_checks_passed_but_no_pull_request_is_a_setup_fault(self):
        """Run 46845120930: the App could not get a token."""
        line = record(published="false", pull="")
        self.assertEqual(line["reason"], "publish-failed")

    def test_nothing_but_numbers_dates_and_codes_gets_in(self):
        line = record(a1_cost="1e9", a2_cost="-5", plan_cost="lots", pull="45; rm", revision="true")
        self.assertEqual((line["cost_usd"], line["pull"], line["revision"]), (0.0, None, True))
        for bad in ({"started": "yesterday"}, {"a1_result": "success; echo"}):
            with self.assertRaises(SystemExit):
                record(**bad)
        with self.assertRaises(SystemExit):
            record(issue="36x")

    def test_a_saving_known_for_only_some_steps_is_unknown_for_the_run(self):
        known = '{"input_tokens":5,"cache_read_tokens":900,"output_tokens":10,"saved_usd":0.01}'
        unknown = '{"input_tokens":5,"output_tokens":10,"saved_usd":null}'
        self.assertIsNone(record(plan_usage=known, a1_usage=unknown)["usage"]["saved_usd"])
        self.assertEqual(record(plan_usage=known, a1_usage=known)["usage"]["saved_usd"], 0.02)

    def test_reading_skips_broken_lines(self):
        good = json.dumps(record())
        lines = ledger.read("\n".join([good, "not json", json.dumps({"v": 2, "issue": 1, "run": 1}), "[]", good, ""]))
        self.assertEqual(len(lines), 2)


DAY_ONE = [
    record(run="46844074306", issue="17", started="2026-12-02T08:44:18Z", a1_passed="", a1_cost="0", published="false", pull="",
           a1_reason="no model credential was configured"),
    record(run="46845120930", issue="17", started="2026-12-02T08:50:50Z", a1_cost="0.03", published="false", pull=""),
    record(run="46849994123", issue="17", started="2026-12-02T09:20:25Z", a1_cost="0.04", pull="22"),
    record(run="46897853272", issue="35", started="2026-12-02T14:01:26Z", a1_cost="0.04", pull="39"),
    record(run="46900636022", issue="37", started="2026-12-02T14:16:11Z", a1_cost="0.04", pull="42"),
    record(run="46905061838", issue="36", started="2026-12-02T14:39:04Z", a1_result="failure", a1_passed="false", a1_cost="0.13",
           a1_reason="the build or the unit tests failed on the agent's changes", a2_result="cancelled", a2_cost="0.04",
           published="false", pull=""),
    record(run="46910467174", issue="36", started="2026-12-02T15:06:07Z", a1_cost="0.13", pull="45"),
]


def pull(number, issue, created, merged=None, closed=None, repo="zbencz3/kountr", ref=None):
    return {"number": number, "head": {"ref": ref or f"agent/issue-{issue}", "repo": {"full_name": repo}},
            "created_at": created, "merged_at": merged, "closed_at": closed or merged, "title": "never read"}


PULLS = [pull(22, 17, "2026-12-02T09:31:36Z", "2026-12-02T12:12:20Z"), pull(39, 35, "2026-12-02T14:15:45Z", "2026-12-02T14:34:05Z"),
         pull(42, 37, "2026-12-02T14:38:29Z"), pull(45, 36, "2026-12-02T15:21:24Z"),
         pull(40, 0, "2026-12-02T15:00:00Z", ref="fix/review-client-order"), pull(9, 5, "2026-12-01T00:00:00Z", repo="stranger/kountr")]


class MetricsTests(unittest.TestCase):
    def test_the_numbers_of_the_first_day(self):
        built = metrics.build(DAY_ONE, metrics.agent_pulls(PULLS, "zbencz3/kountr"))
        self.assertEqual(built["runs"], 7)
        self.assertEqual(built["first_pass"], {"k": 5, "n": 6, "rate": 0.833, "low": 0.436, "high": 0.97})
        self.assertEqual(built["pulls"], {"opened": 4, "merged": 2, "closed": 0, "open": 2})
        self.assertEqual(built["acceptance"], {"k": 2, "n": 2, "rate": 1.0, "low": 0.342, "high": 1.0})
        self.assertEqual(built["spend"], {"total": 0.45, "per_merged": 0.23})
        self.assertEqual(built["hours"], {"first_run_to_pull": 0.6, "pull_to_merge": 1.5})
        self.assertEqual([(item["code"], item["count"]) for item in built["without_pull"]],
                         [("check-did-not-finish", 1), ("no-credential", 1), ("publish-failed", 1)])
        self.assertEqual(built["weeks"], [{"week": "2026-W49", "runs": 7, "pulls": 4, "spend": 0.45}])
        self.assertEqual([run["issue"] for run in built["recent"]], [36, 36, 37, 35, 17, 17, 17])

    def test_what_each_merged_pull_request_cost_counts_the_runs_that_failed(self):
        built = metrics.build(DAY_ONE, metrics.agent_pulls(PULLS, "zbencz3/kountr"))
        self.assertEqual(built["per_merged_pull"], [
            {"pull": 22, "issue": 17, "runs": 3, "spend": 0.07, "spend_without_pull": 0.03},
            {"pull": 39, "issue": 35, "runs": 1, "spend": 0.04, "spend_without_pull": 0.0},
        ])

    def test_caching_figures_cover_only_the_runs_that_reported_usage(self):
        usage = '{"input_tokens":6,"cache_read_tokens":17581,"cache_write_tokens":7650,"output_tokens":590,"api_ms":7677,"saved_usd":0.018104}'
        runs = DAY_ONE + [record(run="47100000000", issue="38", started="2026-12-04T09:00:00Z", a1_usage=usage, pull="50")]
        cache = metrics.build(runs, {})["caching"]
        self.assertEqual(cache, {"runs": 1, "prompt_tokens": 25237, "output_tokens": 590, "read_share": 0.697,
                                 "saved_usd": 0.02, "model_seconds_median": 7.7})
        self.assertEqual(metrics.build(DAY_ONE, {})["caching"], {"runs": 0, "prompt_tokens": 0, "output_tokens": 0, "read_share": None,
                                                                 "saved_usd": None, "model_seconds_median": None})

    def test_a_closed_pull_request_counts_against_acceptance(self):
        built = metrics.build(DAY_ONE, metrics.agent_pulls(PULLS + [pull(42, 37, "2026-12-02T14:38:29Z", closed="2026-12-02T18:00:00Z")], "zbencz3/kountr"))
        self.assertEqual((built["acceptance"]["k"], built["acceptance"]["n"]), (2, 3))

    def test_nothing_yet_gives_no_rates_rather_than_zero_percent(self):
        built = metrics.build([], {})
        self.assertEqual((built["runs"], built["first_pass"]["rate"], built["acceptance"]["rate"], built["spend"]["per_merged"]),
                         (0, None, None, None))
        self.assertEqual(metrics.share(0, 4)["low"], 0.0)
        self.assertEqual(metrics.share(4, 4)["high"], 1.0)


class WorkflowTests(unittest.TestCase):
    GATE = (WORKFLOWS / "gate-a.yml").read_text()
    RECORD = GATE[GATE.index("\n  record:\n"):GATE.index("\n  next:\n")]

    def test_every_run_that_had_its_turn_is_recorded_however_it_ended(self):
        self.assertIn("if: always() && needs.freeze.outputs.approved == 'true' && needs.turn.outputs.go == 'true'", self.RECORD)
        self.assertIn("python3 -I pipeline/scripts/pipeline/ledger.py", self.RECORD)

    def test_every_model_step_s_usage_reaches_the_ledger(self):
        for step in ("plan", "a1", "a2"):
            self.assertIn(f'--{step}-usage "${step.upper()}_USAGE"', self.RECORD)
        self.assertIn("PLAN_USAGE: ${{ needs.plan.outputs.usage }}", self.RECORD)
        self.assertIn("A1_USAGE: ${{ needs.attempt1.outputs.usage }}", self.RECORD)
        self.assertIn("A2_USAGE: ${{ needs.attempt2.outputs.usage }}", self.RECORD)
        plan = self.GATE[self.GATE.index("\n  plan:\n"):self.GATE.index("\n  plan_post:\n")]
        self.assertIn("usage: ${{ steps.run.outputs.usage }}", plan)
        attempt = (WORKFLOWS / "agent-attempt.yml").read_text()
        self.assertIn("value: ${{ jobs.agent.outputs.usage }}", attempt)
        self.assertIn("usage: ${{ steps.run.outputs.usage }}", attempt)

    def test_a_ledger_hiccup_does_not_fail_the_agent_s_run(self):
        self.assertIn("continue-on-error: true", self.RECORD)

    def test_the_job_with_a_write_token_handles_no_issue_or_pull_request_text(self):
        for text in ("github.event.issue", "github.event.pull_request", "title", "body", "comments"):
            self.assertNotIn(text, self.RECORD)
        self.assertIn("permission-contents: write", self.RECORD)
        self.assertNotIn("permission-pull-requests", self.RECORD)
        self.assertIn("persist-credentials: false", self.RECORD)
        self.assertIn("HEAD:refs/heads/pipeline-data", self.RECORD)
        self.assertNotIn("refs/heads/main", self.RECORD)

    def test_the_page_reads_the_ledger_from_its_branch(self):
        pages = (WORKFLOWS / "pages.yml").read_text()
        self.assertIn("contents/runs.jsonl?ref=pipeline-data", pages)
        self.assertIn('--ledger "$RUNNER_TEMP/runs.jsonl"', pages)


if __name__ == "__main__":
    unittest.main()
