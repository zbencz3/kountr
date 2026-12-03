"""Properties of the agent workflows that keep a secret away from anything the agent wrote.

These read the workflow files as text. They cannot prove the workflows are safe; they stop the
specific mistakes that were made once from being made again unnoticed.
"""
import re
import unittest
from pathlib import Path

WORKFLOWS = Path(__file__).resolve().parents[2] / ".github" / "workflows"


def job(text, name):
    """The text of one job, from its `  name:` line to the next job at the same indent."""
    match = re.search(rf"^  {re.escape(name)}:\n(.*?)(?=^  [a-z0-9_]+:\n|\Z)", text, re.MULTILINE | re.DOTALL)
    assert match, f"job {name} not found"
    return match.group(1)


class AgentAttemptTests(unittest.TestCase):
    TEXT = (WORKFLOWS / "agent-attempt.yml").read_text()

    def test_the_job_that_runs_the_agent_s_code_holds_no_secret(self):
        check = job(self.TEXT, "check")
        self.assertNotIn("secrets.", check)
        self.assertNotIn("environment:", check)
        self.assertNotIn("github.token", check)
        self.assertRegex(check, r"permissions:\n      contents: read\n    outputs")

    def test_the_job_that_holds_the_credential_runs_nothing_the_agent_wrote(self):
        agent = job(self.TEXT, "agent")
        self.assertIn("secrets.ANTHROPIC_API_KEY", agent)
        for forbidden in ("xcodebuild", "verify.sh", "xcodegen", "simctl", "npm test", "swift "):
            self.assertNotIn(forbidden, agent)
        self.assertEqual(agent.count("secrets."), 2)  # both on the one step that runs the agent

    def test_protected_paths_are_refused_before_anything_is_built(self):
        check = job(self.TEXT, "check")
        self.assertLess(check.index("protected_paths.py"), check.index("verify.sh"))
        self.assertLess(check.index("protected_paths.py"), check.index("xcode-select"))
        self.assertIn("if: steps.protected.outputs.state == 'clean'", check)

    def test_the_check_script_comes_from_the_untouched_checkout(self):
        check = job(self.TEXT, "check")
        self.assertIn('pipeline/scripts/pipeline/verify.sh --repo "$PWD/work"', check)
        self.assertNotIn("work/scripts/", self.TEXT)

    def test_a_patch_is_only_used_if_it_is_the_one_the_agent_job_produced(self):
        self.assertGreaterEqual(self.TEXT.count("shasum -a 256"), 3)
        self.assertIn('[ "$actual" != "$PATCH_SHA256" ]', job(self.TEXT, "check"))


class GateWorkflowTests(unittest.TestCase):
    TEXT = (WORKFLOWS / "gate-a.yml").read_text()

    def test_no_interpreter_starts_inside_the_patched_checkout(self):
        for name in ("gate-a.yml", "agent-attempt.yml"):
            text = (WORKFLOWS / name).read_text()
            for match in re.finditer(r"^.*python3.*$", text, re.MULTILINE):
                self.assertIn("python3 -I", match.group(0), f"{name}: {match.group(0).strip()}")
            publish_like = text if name == "gate-a.yml" else job(text, "check")
            self.assertNotIn("working-directory: work", publish_like)
            self.assertNotRegex(publish_like, r"\bcd work\b")

    def test_the_branch_name_is_built_from_the_issue_number_not_read_from_a_file(self):
        publish = job(self.TEXT, "publish")
        self.assertEqual(publish.count('branch="agent/issue-$ISSUE"'), 2)
        self.assertNotIn('["branch"]', publish)
        self.assertIn('[[ "$ISSUE" =~ ^[0-9]+$ ]]', job(self.TEXT, "freeze"))

    def test_the_task_is_frozen_from_the_event_that_carried_the_label(self):
        freeze = job(self.TEXT, "freeze")
        self.assertIn('--issue "$GITHUB_EVENT_PATH"', freeze)
        self.assertIn("edited after triage", freeze)

    def test_the_publish_job_has_no_model_credential_and_asks_for_two_permissions_only(self):
        publish = job(self.TEXT, "publish")
        self.assertNotIn("ANTHROPIC", publish)
        self.assertNotIn("CLAUDE_CODE", publish)
        self.assertIn("permission-contents: write", publish)
        self.assertIn("permission-pull-requests: write", publish)

    def test_unrelated_label_events_cannot_displace_a_waiting_approval(self):
        self.assertNotRegex(self.TEXT, r"(?m)^concurrency:")

    def test_the_model_credential_is_passed_to_each_attempt_by_name(self):
        """An environment secret reaches a reusable workflow only if the caller names it; otherwise it is empty."""
        attempt = (WORKFLOWS / "agent-attempt.yml").read_text()
        declared = attempt[attempt.index("    secrets:\n"):attempt.index("    outputs:\n")]
        for name in ("ANTHROPIC_API_KEY", "CLAUDE_CODE_OAUTH_TOKEN"):
            self.assertIn(f"      {name}:\n", declared)
            passed = re.findall(rf"^      {name}: \$\{{\{{ secrets\.{name} \}}\}}$", self.TEXT, re.MULTILINE)
            self.assertEqual(len(passed), 2, name)  # once for attempt 1, once for attempt 2
        self.assertNotIn("secrets: inherit", self.TEXT)

    def test_artifacts_are_fetched_by_name_not_by_pattern(self):
        for name in ("gate-a.yml", "agent-attempt.yml"):
            self.assertNotIn("pattern:", (WORKFLOWS / name).read_text(), name)

    def test_a_successful_run_replaces_an_earlier_failure_s_comment_and_label(self):
        report = self.TEXT[self.TEXT.index("\n  report:\n"):]
        success = report[report.index('if [ "$PUBLISHED" = "true" ]; then'):report.index("last=1")]
        self.assertIn("labels/needs-human", success)
        self.assertIn("'### The agent opened a pull request'", success)
        self.assertIn('--marker "<!-- kountr:agent-run -->"', success)
        # Only a number read back from GitHub is put in the comment, never a title.
        self.assertIn('[[ "$pr" =~ ^[0-9]+$ ]]', success)

    def test_only_one_agent_runs_at_a_time(self):
        self.assertIn("group: agent-model", job((WORKFLOWS / "agent-attempt.yml").read_text(), "agent"))

    def test_every_agent_workflow_has_the_kill_switch(self):
        for name in ("gate-a.yml", "triage.yml"):
            self.assertIn("vars.AGENT_ENABLED == 'true'", (WORKFLOWS / name).read_text(), name)


if __name__ == "__main__":
    unittest.main()


class TidyTests(unittest.TestCase):
    TEXT = (WORKFLOWS / "tidy.yml").read_text()

    def test_progress_labels_come_off_and_describing_labels_stay(self):
        """Issue 17 closed still carrying agent:go, agent:pr-open and needs-human."""
        import json
        known = {label["name"] for label in json.loads((WORKFLOWS.parents[1] / "scripts" / "pipeline" / "labels.json").read_text())}
        line = next(line for line in self.TEXT.splitlines() if line.strip().startswith("for label in"))
        removed = set(line.split(" in ", 1)[1].rsplit(";", 1)[0].split())
        self.assertEqual(removed, {"ready-for-gate", "needs-info", "needs-human", "agent:go", "agent:queued", "agent:pr-open"})
        self.assertLessEqual(removed, known)
        self.assertFalse(any(name.startswith(("type:", "area:", "size:", "risk:")) for name in removed))

    def test_it_holds_one_permission_and_reads_nothing_but_the_number(self):
        self.assertIn("types: [closed]", self.TEXT)
        self.assertIn("permissions: {}", self.TEXT)
        self.assertEqual(self.TEXT.count("issues: write"), 1)
        self.assertNotIn("secrets.", self.TEXT)
        self.assertNotIn("checkout", self.TEXT.split("jobs:")[1])
        self.assertNotIn("github.event.issue.title", self.TEXT)
        self.assertNotIn("github.event.issue.body", self.TEXT)
        self.assertIn('[[ "$ISSUE" =~ ^[0-9]+$ ]]', self.TEXT)

    def test_a_merged_agent_change_gets_one_comment_with_fixed_words(self):
        self.assertIn("github.event.issue.state_reason == 'completed' && contains(github.event.issue.labels.*.name, 'agent:pr-open')", self.TEXT)
        self.assertIn("if: env.AGENT_CHANGE_MERGED == 'true'", self.TEXT)
        self.assertIn("actions/workflows/release.yml", self.TEXT)
        self.assertIn("https://zbencz3.github.io/kountr/", self.TEXT)
        # The labels are read before they are removed: the value is fixed when the job starts.
        self.assertLess(self.TEXT.index("AGENT_CHANGE_MERGED:"), self.TEXT.index("for label in"))

    def test_a_feature_closes_only_when_every_task_under_it_is_done(self):
        self.assertIn("github.event.issue.state_reason == 'completed' && contains(github.event.issue.labels.*.name, 'from-spec')", self.TEXT)
        self.assertIn("if: env.FEATURE_TASK_DONE == 'true'", self.TEXT)
        self.assertIn('repos/$REPO/issues/$ISSUE/parent', self.TEXT)
        self.assertIn('[[ "$parent" =~ ^[1-9][0-9]{0,8}$ ]]', self.TEXT)
        # A task that is still open, or closed as not planned, keeps the feature open.
        self.assertIn('select(.state != "closed" or .state_reason != "completed")', self.TEXT)
        self.assertIn('[ "$open_or_skipped" -ne 0 ]', self.TEXT)
        self.assertIn("-f state=closed -f state_reason=completed", self.TEXT)
        # A missing parent is said, not swallowed.
        self.assertIn("has no feature above it (GitHub answered: $parent)", self.TEXT)


class RerunTests(unittest.TestCase):
    """A macOS job that GitHub cancels after fifteen minutes in the queue is run again, not blamed on the change."""

    TEXT = (WORKFLOWS / "rerun.yml").read_text()

    def test_only_a_failed_run_is_retried_and_at_most_twice(self):
        self.assertIn("if: github.event.workflow_run.conclusion == 'failure' && github.event.workflow_run.run_attempt < 3", self.TEXT)
        # A run cancelled as a whole was replaced by a newer push: retrying it would cancel the newer one.
        self.assertNotIn("conclusion == 'cancelled' ||", self.TEXT)

    def test_a_job_counts_only_if_it_waited_long_and_ran_no_step(self):
        self.assertIn('select(.conclusion == "cancelled" and ((.steps // []) | length) == 0)', self.TEXT)
        self.assertIn(">= 600)", self.TEXT)
        self.assertIn('gh run rerun "$RUN_ID" --repo "$REPO" --failed', self.TEXT)
        self.assertLess(self.TEXT.index('if [ "$never" = "0" ]'), self.TEXT.index("gh run rerun"))

    def test_it_holds_one_permission_and_uses_only_the_run_s_number(self):
        self.assertIn("permissions: {}", self.TEXT)
        self.assertEqual(self.TEXT.count("actions: write"), 1)
        self.assertNotIn("checkout", self.TEXT.split("jobs:")[1])
        self.assertNotIn("secrets.", self.TEXT)
        for field in ("head_branch", "display_title", "head_commit", "pull_requests"):
            self.assertNotIn(field, self.TEXT)
        self.assertIn('[[ "$RUN_ID" =~ ^[1-9][0-9]{0,18}$ ]]', self.TEXT)

    def test_it_watches_the_workflows_that_use_macos_runners(self):
        for name, file in (("CI", "ci.yml"), ("Gate A and agent run", "gate-a.yml")):
            self.assertIn(f'"{name}"', self.TEXT)
            self.assertTrue((WORKFLOWS / file).read_text().startswith(f"name: {name}\n"))


class GeneratedProjectTests(unittest.TestCase):
    """The Xcode project is generated from project.yml everywhere and never committed.

    Committed, it clashed between agent pull requests that each added a file (#42 after #45 was merged),
    and before that it was missing from them (#45's first CI run). Generated everywhere, neither can happen.
    """

    ROOT = WORKFLOWS.parents[1]

    def test_the_project_is_not_in_the_repository(self):
        import subprocess
        tracked = subprocess.run(["git", "-C", str(self.ROOT), "ls-files", "Kount.xcodeproj"], capture_output=True, text=True).stdout
        self.assertEqual(tracked.strip(), "")
        self.assertIn("\nKount.xcodeproj/\n", (self.ROOT / ".gitignore").read_text())

    def test_every_job_that_builds_generates_the_project_first(self):
        for name in ("ci.yml", "release.yml", "agent-attempt.yml"):
            text = (WORKFLOWS / name).read_text()
            for match in re.finditer(r"\n  ([a-z0-9-]+):\n", text):
                body = job(text, match.group(1))
                builds = [m.start() for m in re.finditer(r"xcodebuild(?! -version)\b", body)]
                if not builds:
                    continue
                first_build = builds[0]
                generates = [index for index in (body.find("xcodegen generate"), body.find("verify.sh"), body.find("screenshots.sh")) if index >= 0]
                self.assertTrue(generates and min(generates) < first_build, f"{name}:{match.group(1)} builds before generating the project")
                self.assertIn("XcodeGen", body, f"{name}:{match.group(1)} does not install XcodeGen")

    def test_no_workflow_commits_or_hands_over_a_project(self):
        for path in WORKFLOWS.glob("*.yml"):
            text = path.read_text()
            self.assertNotIn("add Kount.xcodeproj", text, path.name)
            self.assertNotIn("project_sha256", text, path.name)
            self.assertNotIn("committed Xcode project matches", text, path.name)
