"""The status file the live page reads, and the workflow that publishes it."""
import json
import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "pipeline"))
import site_status  # noqa: E402

NOW = datetime(2026, 12, 2, 9, 30, tzinfo=timezone.utc)


def run(run_id, name, status, conclusion=None, started="2026-12-02T09:00:00Z", path=None, **extra):
    return {"id": run_id, "name": name, "display_title": name, "status": status, "conclusion": conclusion,
            "path": path or f".github/workflows/{name.lower()}.yml", "run_started_at": started, "created_at": started,
            "html_url": f"https://example.test/runs/{run_id}", "head_branch": "main", "event": "push",
            "actor": {"login": "someone"}, "head_commit": {"message": "not for the page"}, **extra}


def fetcher(runs, issues, jobs):
    calls = []

    def fetch(path):
        calls.append(path)
        if path.startswith("actions/runs?"):
            return {"workflow_runs": runs}
        if path.startswith("issues?"):
            return issues
        return {"jobs": jobs[int(path.split("/")[2])]}

    fetch.calls = calls
    return fetch


class BuildTests(unittest.TestCase):
    def test_jobs_are_read_for_the_newest_release_and_agent_run_that_did_something(self):
        runs = [
            run(5, "Release", "completed", "skipped", "2026-12-02T09:20:00Z"),
            run(4, "Release", "completed", "success", "2026-12-02T08:00:00Z"),
            run(3, "Issue #17", "in_progress", None, "2026-12-02T09:10:00Z", path=site_status.AGENT_FILE),
            run(2, "Gate A and agent run", "completed", "failure", "2026-12-02T08:50:00Z", path=site_status.AGENT_FILE),
            run(1, "CI", "completed", "success"),
        ]
        jobs = {4: [{"name": "Build", "status": "completed", "conclusion": "success", "steps": [{"name": "a"}, {"name": "b"}], "runner_name": "x"}],
                3: [{"name": "Attempt 1 / Agent edits the code", "status": "in_progress", "conclusion": None, "steps": []}]}
        fetch = fetcher(runs, [], jobs)
        status = site_status.build(fetch, NOW)
        self.assertEqual(status["at"], "2026-12-02T09:30:00+00:00")
        self.assertEqual(status["releaseJobs"], [{"name": "Build", "status": "completed", "conclusion": "success", "steps": [{}, {}]}])
        self.assertEqual(status["agentJobs"][0]["name"], "Attempt 1 / Agent edits the code")
        self.assertEqual(sorted(call for call in fetch.calls if "/jobs" in call), ["actions/runs/3/jobs?per_page=30", "actions/runs/4/jobs?per_page=30"])

    def test_only_what_the_page_draws_is_published(self):
        status = site_status.build(fetcher([run(1, "CI", "completed", "success")], [], {}), NOW)
        self.assertEqual(set(status["runs"][0]), set(site_status.RUN_FIELDS))
        self.assertEqual(status["releaseJobs"], [])

    def test_this_workflow_s_own_runs_are_left_out(self):
        runs = [run(2, "Pipeline site", "in_progress", path=site_status.OWN_FILE), run(1, "CI", "completed", "success")]
        status = site_status.build(fetcher(runs, [], {}), NOW)
        self.assertEqual([item["id"] for item in status["runs"]], [1])
        self.assertFalse(site_status.in_flight(runs))

    def test_an_issue_title_is_cleaned_and_a_pull_request_is_marked(self):
        issues = [
            {"number": 7, "title": "Fix <script>alert(1)</script> the `label` @zbencz3 <!-- hidden -->", "html_url": "https://example.test/7",
             "labels": [{"name": "ready-for-gate", "color": "fff"}], "body": "never published", "user": {"login": "stranger"}},
            {"number": 8, "title": "A pull request", "html_url": "https://example.test/8", "labels": [], "pull_request": {"url": "x"}},
        ]
        first, second = site_status.build(fetcher([], issues, {}), NOW)["issues"]
        self.assertEqual(set(first), {"number", "title", "html_url", "labels"})
        self.assertEqual(first["labels"], [{"name": "ready-for-gate"}])
        for forbidden in ("<", ">", "`", "@", "hidden", "alert"):
            self.assertNotIn(forbidden, first["title"])
        self.assertEqual(second["pull_request"], {})

    def test_a_run_waiting_for_a_person_is_not_in_flight(self):
        self.assertTrue(site_status.in_flight([run(1, "CI", "queued")]))
        self.assertTrue(site_status.in_flight([run(1, "CI", "in_progress")]))
        self.assertFalse(site_status.in_flight([run(1, "Release", "waiting"), run(2, "CI", "completed", "success")]))


class QueueTests(unittest.TestCase):
    def test_an_issue_waiting_for_the_agent_says_since_when(self):
        issues = [{"number": 9, "title": "Queued", "html_url": "u", "labels": [{"name": "agent:queued"}]},
                  {"number": 8, "title": "Not queued", "html_url": "u", "labels": [{"name": "ready-for-gate"}]}]
        asked = []

        def fetch(path):
            asked.append(path)
            if path.startswith("actions/runs?"):
                return {"workflow_runs": []}
            if path.startswith("issues?"):
                return issues
            return [{"event": "labeled", "created_at": "2026-12-02T10:00:00Z", "label": {"name": "agent:queued"}}]

        first, second = site_status.build(fetch, NOW)["issues"]
        self.assertEqual(first["queued_at"], "2026-12-02T10:00:00Z")
        self.assertNotIn("queued_at", second)
        self.assertEqual([path for path in asked if "/events" in path], ["issues/9/events?per_page=100"])

    def test_the_jobs_shown_are_those_of_the_run_doing_the_work(self):
        """A later approval starts a short run that only finds it must wait; it must not hide the working run."""
        working = run(3, "Issue #17", "in_progress", None, "2026-12-02T09:00:00Z", path=site_status.AGENT_FILE)
        waiting = run(4, "Issue #18", "in_progress", None, "2026-12-02T09:10:00Z", path=site_status.AGENT_FILE)
        finished = run(5, "Issue #18", "completed", "success", "2026-12-02T09:11:00Z", path=site_status.AGENT_FILE)
        self.assertEqual(site_status.agent_run_to_show([waiting, working])["id"], 3)
        self.assertEqual(site_status.agent_run_to_show([finished, working])["id"], 3)
        self.assertEqual(site_status.agent_run_to_show([finished])["id"], 5)
        self.assertIsNone(site_status.agent_run_to_show([run(1, "CI", "in_progress")]))


class UnreleasedTests(unittest.TestCase):
    """What main has that testers do not: the page offers a release only when the app itself changed."""

    def fetch(self, refs, files, ahead=4):
        def fetch(path):
            if path == "git/matching-refs/tags/v":
                return [{"ref": ref} for ref in refs]
            self.assertEqual(path, "compare/v1.0-build26120102...main")
            return {"ahead_by": ahead, "files": [{"filename": name} for name in files]}
        return fetch

    REFS = ["refs/tags/v1.0-build26120101", "refs/tags/v1.0-build26120102", "refs/tags/v0.9-build26110109",
            "refs/tags/vnext", "refs/tags/v1.0-build2612010"]

    def test_the_newest_build_is_compared_with_main(self):
        result = site_status.unreleased(self.fetch(self.REFS, ["Kount/Views/Components/EmptyStateView.swift", "docs/release.md"]))
        self.assertEqual(result, {"tag": "v1.0-build26120102", "commits": 4, "app_changed": True})

    def test_pipeline_docs_and_test_changes_give_testers_nothing_new(self):
        quiet = ["site/app.js", ".github/workflows/ci.yml", "scripts/pipeline/verify.sh", "docs/product/product.md", "KountTests/WhatsNewTests.swift", "README.md"]
        self.assertFalse(site_status.unreleased(self.fetch(self.REFS, quiet))["app_changed"])
        for path in ("Kount/Resources/WhatsNew/2026-12-02-issue-35.json", "KountWidget/KountWidget.swift", "Shared/Models/TrackedEvent.swift", "project.yml"):
            self.assertTrue(site_status.unreleased(self.fetch(self.REFS, [path]))["app_changed"], path)

    def test_a_comparison_too_long_to_list_counts_as_an_app_change(self):
        self.assertTrue(site_status.unreleased(self.fetch(self.REFS, ["docs/x.md"] * 300))["app_changed"])

    def test_no_release_yet_means_nothing_to_compare(self):
        self.assertIsNone(site_status.unreleased(lambda path: []))
        self.assertIsNone(site_status.unreleased(lambda path: [{"ref": "refs/tags/vnext"}]))

    def test_the_tag_pattern_is_the_release_workflow_s(self):
        sys.path.insert(0, str(ROOT / "scripts" / "release"))
        import plan
        for tag in ("v1.0-build26120101", "v1.2.3-build26120101", "v1-build26120101", "v1.0-build2612010"):
            self.assertEqual(bool(plan.TAG.match(tag)), bool(site_status.RELEASE_TAG.match(f"refs/tags/{tag}")), tag)


class OpenPullsTests(unittest.TestCase):
    def test_only_number_link_and_branch_are_published(self):
        pulls = [{"number": 39, "html_url": "https://example.test/pull/39", "head": {"ref": "agent/issue-35", "sha": "x"}, "title": "never published", "body": "nor this", "user": {"login": "app"}},
                 {"number": 40, "html_url": "https://example.test/pull/40", "head": {"ref": "x" * 500}}, {"number": 41, "html_url": "u", "head": None}]
        result = site_status.open_pulls(lambda path: pulls if path == "pulls?state=open&per_page=50" else self.fail(path))
        self.assertEqual(result[0], {"number": 39, "html_url": "https://example.test/pull/39", "head": "agent/issue-35"})
        self.assertEqual(len(result[1]["head"]), 120)
        self.assertEqual(result[2]["head"], "")
        self.assertTrue(all(set(pull) == {"number", "html_url", "head"} for pull in result))


class PageContractTests(unittest.TestCase):
    """The file's shape is what site/state.js reads; the names must stay in step."""

    def test_the_keys_are_the_ones_the_page_reads(self):
        status = site_status.build(fetcher([], [], {}), NOW)
        self.assertEqual(set(status), {"at", "runs", "releaseJobs", "agentJobs", "issues"})
        app = (ROOT / "site" / "app.js").read_text()
        self.assertIn('const STATUS_FILE = "status.json";', app)
        self.assertIn("deriveCanvas(status)", app)
        self.assertNotIn("api.github.com", app)
        self.assertIn("connect-src 'self';", (ROOT / "site" / "index.html").read_text())

    def test_the_workflow_names_match(self):
        state = (ROOT / "site" / "state.js").read_text()
        self.assertIn(f'".github/workflows/gate-a.yml"', state)
        self.assertEqual(site_status.AGENT_FILE, ".github/workflows/gate-a.yml")
        self.assertTrue((ROOT / site_status.AGENT_FILE).exists())
        self.assertTrue((ROOT / ".github/workflows/release.yml").read_text().startswith(f"name: {site_status.RELEASE_NAME}\n"))
        self.assertTrue((ROOT / site_status.OWN_FILE).exists())


class WorkflowTests(unittest.TestCase):
    TEXT = (ROOT / ".github" / "workflows" / "pages.yml").read_text()

    def job(self, name):
        start = self.TEXT.index(f"\n  {name}:\n")
        rest = self.TEXT[start + 1:]
        nxt = [rest.index(f"\n  {other}:\n") for other in ("status", "deploy", "again") if f"\n  {other}:\n" in rest[1:] and other != name]
        return rest[: min(nxt)] if nxt else rest

    def test_the_job_that_reads_strangers_text_can_only_read(self):
        status = self.job("status")
        self.assertNotIn("write", status.split("steps:")[0])
        self.assertIn("python3 -I scripts/pipeline/site_status.py", status)

    def test_the_job_that_publishes_does_not_run_the_status_script(self):
        deploy = self.job("deploy")
        self.assertIn("pages: write", deploy)
        self.assertNotIn("site_status.py", deploy)
        self.assertNotIn("actions: write", deploy)
        self.assertIn("status.json", deploy)

    def test_the_job_that_restarts_the_workflow_sees_one_flag_and_is_bounded(self):
        again = self.job("again")
        # A publish that failed once (it did: "No artifacts named github-pages") must not end the chain.
        self.assertIn("if: always() && needs.status.outputs.in_flight == 'true'", again)
        self.assertEqual(again.count("permissions:\n      actions: write\n"), 1)
        self.assertIn('[ "$ROUND" -ge 45 ]', again)
        self.assertIn("select(.id > $RUN_ID", again)
        self.assertNotIn("checkout", again)

    def test_an_older_run_steps_aside_instead_of_being_cancelled(self):
        """The first burst on main left two runs 'cancelled': they had queued behind each other to publish."""
        status = self.job("status")
        self.assertLess(status.index("Step aside if a newer run"), status.index("actions/checkout"))
        self.assertIn("select(.id > $RUN_ID", status)
        self.assertEqual(status.count("if: steps.newer.outputs.superseded != 'true'"), 3)
        self.assertIn("if: needs.status.outputs.superseded != 'true'", self.job("deploy"))
        # A run that stepped aside wrote no status, so it has no "in flight" answer and starts nothing.
        self.assertIn("if: always() && needs.status.outputs.in_flight == 'true'", self.job("again"))

    def test_the_privacy_page_is_published(self):
        # Apple's beta review for external testers needs a privacy policy URL that loads.
        copy = next(line for line in self.TEXT.splitlines() if line.strip().startswith("cp site/"))
        self.assertIn("site/privacy.html", copy)
        page = (ROOT / "site" / "privacy.html").read_text()
        self.assertIn("<title>Kountr privacy policy</title>", page)
        self.assertNotIn("<script", page)

    def test_it_runs_when_the_pipeline_moves(self):
        for name in ("CI", "Triage", "Gate A and agent run", "Review agent", "Release"):
            self.assertIn(f'"{name}"', self.TEXT)
            self.assertTrue(any(path.read_text().startswith(f"name: {name}\n") for path in (ROOT / ".github" / "workflows").glob("*.yml")), name)
        self.assertIn("types: [requested, in_progress, completed]", self.TEXT)
        self.assertNotIn("pull_request_target", self.TEXT)


if __name__ == "__main__":
    unittest.main()
