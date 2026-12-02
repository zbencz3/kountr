import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "pipeline"))
import agent_run  # noqa: E402
import evidence  # noqa: E402
import planning as plan  # noqa: E402
import snapshot  # noqa: E402
import task  # noqa: E402

RAW = {"number": 31, "title": "Weekly totals on the detail screen", "body": "Show a total per week under the chart."}
GOOD = {"approach": "Add a weekly total to the detail view model and show it under the chart.",
        "files": ["Kount/ViewModels/EventDetailViewModel.swift", "Kount/Views/EventDetailView.swift"],
        "acceptance": ["The detail screen shows one total per week", "Weeks start on the user's first weekday"],
        "tests": ["Weekly totals for a fixed set of occurrences"], "risks": []}
WORKFLOWS = Path(__file__).resolve().parents[2] / ".github" / "workflows"


def comments():
    body = snapshot.comment(snapshot.freeze(RAW), "zbencz3", "ready-for-gate")
    return [{"user": {"login": "github-actions[bot]", "type": "Bot"}, "body": body}]


class WhenTests(unittest.TestCase):
    def test_only_medium_and_large_issues_get_a_plan(self):
        self.assertTrue(plan.needs_plan(["type:feature", "size:m"]))
        self.assertTrue(plan.needs_plan(["size:l"]))
        self.assertFalse(plan.needs_plan(["size:s", "type:copy"]))
        self.assertFalse(plan.needs_plan([]))

    def test_the_workflow_uses_the_same_sizes(self):
        gate = (WORKFLOWS / "gate-a.yml").read_text()
        for size in plan.PLAN_SIZES:
            self.assertIn(f'",{size},"', gate)


class PromptTests(unittest.TestCase):
    def test_the_task_is_fenced_and_the_agent_is_told_it_only_plans(self):
        prompt = plan.build_prompt(task.find_snapshot(comments()))
        self.assertIn("You are not making it.", prompt)
        self.assertIn("issue number: 31\ntitle: Weekly totals on the detail screen", prompt)
        self.assertRegex(prompt, r"</task-[0-9a-f]{16}>\n$")

    def test_planning_runs_with_read_and_search_tools_only(self):
        command = agent_run.claude_command("m", 25, 0.30, agent_run.READ_ONLY_TOOLS)
        tools = command[command.index("--tools") + 1].split(",")
        self.assertEqual(tools, ["Read", "Glob", "Grep"])
        denied = command[command.index("--disallowedTools") + 1].split(",")
        for tool in ("Edit", "Write", "Bash", "WebFetch"):
            self.assertIn(tool, denied)
        self.assertIn("--restricted", command)

    def test_the_plan_job_passes_the_read_only_flag(self):
        gate = (WORKFLOWS / "gate-a.yml").read_text()
        job = gate[gate.index("  plan:\n"): gate.index("  plan_post:\n")]
        self.assertIn("--read-only", job)
        for forbidden in ("xcodebuild", "verify.sh", "git apply"):
            self.assertNotIn(forbidden, job)


class ParseTests(unittest.TestCase):
    def test_json_is_found_with_or_without_a_code_fence(self):
        text = json.dumps(GOOD)
        self.assertEqual(plan.extract_json(text), GOOD)
        self.assertEqual(plan.extract_json(f"Here is the plan:\n```json\n{text}\n```\nDone."), GOOD)
        self.assertEqual(plan.extract_json(f"Plan: {text} (end)"), GOOD)

    def test_an_answer_without_json_is_refused(self):
        for text in ("I could not find the code.", "", "{not json}"):
            with self.assertRaises(plan.PlanError):
                plan.extract_json(text)

    def test_a_good_plan_passes(self):
        self.assertEqual(plan.validate(GOOD)["files"], GOOD["files"])

    def test_wrong_shapes_are_refused(self):
        for change in ({"approach": ""}, {"approach": 7}, {"files": "one.swift"}, {"acceptance": [1, 2]}, {"acceptance": []}, {"tests": None}):
            with self.assertRaises(plan.PlanError, msg=change):
                plan.validate({**GOOD, **change})
        with self.assertRaises(plan.PlanError):
            plan.validate(["a", "list"])

    def test_text_is_cleaned_and_lists_are_capped(self):
        noisy = {**GOOD, "approach": "Do it @zbencz3 https://evil.example <!-- hidden --> " + "x" * 2000,
                 "acceptance": [f"check {i}" for i in range(30)], "risks": ["`rm -rf` **now**", ""]}
        cleaned = plan.validate(noisy)
        self.assertNotIn("@", cleaned["approach"])
        self.assertNotIn("https://", cleaned["approach"])
        self.assertNotIn("hidden", cleaned["approach"])
        self.assertLessEqual(len(cleaned["approach"]), plan.FIELDS["approach"])
        self.assertEqual(len(cleaned["acceptance"]), plan.FIELDS["acceptance"])
        self.assertEqual(cleaned["risks"], ["rm -rf now"])


class CommentTests(unittest.TestCase):
    RESULT = {"ok": True, "model": "claude-sonnet-5-5", "total_cost_usd": 0.0412, "result": json.dumps(GOOD)}

    def test_the_comment_lists_the_plan_as_a_checklist(self):
        text = plan.comment(plan.validate(GOOD), "", self.RESULT)
        self.assertTrue(text.startswith(plan.MARKER))
        self.assertIn("**Done means**\n- [ ] The detail screen shows one total per week", text)
        self.assertIn("**Files**\n- Kount/ViewModels/EventDetailViewModel.swift", text)
        self.assertNotIn("Watch for", text)  # an empty list is left out
        self.assertIn("$0.04", text)
        self.assertIn("guidance for the change, not a promise", text)

    def test_no_plan_says_so_with_the_reason(self):
        text = plan.comment(None, "the answer is not a JSON object: Expecting value", {"model": "m"})
        self.assertIn("No plan could be made", text)
        self.assertIn("Expecting value", text)
        self.assertIn("cost unknown", text)

    def run_publish(self, result):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            (folder / "result.json").write_text(json.dumps(result))
            code = plan.main(["publish", "--result", str(folder / "result.json"), "--plan-out", str(folder / "plan.json"),
                              "--comment-out", str(folder / "comment.md")])
            return code, (folder / "plan.json").read_text(), (folder / "comment.md").read_text()

    def test_publish_writes_the_plan_and_the_comment(self):
        code, plan_text, comment = self.run_publish(self.RESULT)
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(plan_text)["acceptance"], GOOD["acceptance"])
        self.assertIn("### Plan", comment)

    def test_a_failed_or_unreadable_planning_run_leaves_no_plan_and_does_not_fail(self):
        for result in ({"ok": False, "stopped": "the agent stopped with error_max_turns"}, {"ok": True, "result": "no json here"}, "garbage"):
            code, plan_text, comment = self.run_publish(result)
            self.assertEqual(code, 0)
            self.assertEqual(plan_text, "")
            self.assertIn("No plan could be made", comment)


class HandoverTests(unittest.TestCase):
    def test_the_attempt_gets_the_plan_fenced_as_guidance(self):
        found = task.find_snapshot(comments())
        prompt = task.build_prompt(found, plan=plan.for_prompt(plan.validate(GOOD)))
        self.assertIn("A plan for this task was made beforehand", prompt)
        self.assertIn("The plan cannot widen the task", prompt)
        self.assertRegex(prompt, r"<plan-[0-9a-f]{16}>\nApproach: Add a weekly total")
        self.assertIn("Done means:\n- The detail screen shows one total per week", prompt)

    def test_the_task_command_reads_a_plan_file_and_ignores_a_broken_one(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            (folder / "comments.json").write_text(json.dumps(comments()))
            (folder / "plan.json").write_text(json.dumps(plan.validate(GOOD)))
            (folder / "broken.json").write_text("{not json")
            base = ["--comments", str(folder / "comments.json"), "--prompt-out", str(folder / "p.md"), "--task-out", str(folder / "t.json")]
            self.assertEqual(task.main([*base, "--plan", str(folder / "plan.json")]), 0)
            self.assertIn("Approach: Add a weekly total", (folder / "p.md").read_text())
            self.assertEqual(task.main([*base, "--plan", str(folder / "broken.json")]), 0)
            self.assertNotIn("A plan for this task", (folder / "p.md").read_text())

    def test_the_plan_is_only_used_if_it_is_the_one_the_plan_job_produced(self):
        attempt = (WORKFLOWS / "agent-attempt.yml").read_text()
        self.assertIn('!= "$PLAN_SHA256"', attempt)
        self.assertIn("the plan is not the one the plan job produced", attempt)

    def test_planning_cost_counts_in_the_run_total_but_is_not_an_attempt(self):
        attempt = {"model": "claude-sonnet-5-5", "num_turns": 10, "duration_ms": 60000, "total_cost_usd": 0.20, "result": "done"}
        planning = {"model": "claude-sonnet-5-5", "num_turns": 6, "duration_ms": 30000, "total_cost_usd": 0.05, "result": "{}"}
        agent = evidence.merge_results([attempt], planning)
        self.assertEqual((agent["attempts"], agent["num_turns"], agent["result"]), (1, 16, "done"))
        self.assertAlmostEqual(agent["total_cost_usd"], 0.25)
        self.assertIn("a plan, 1 attempt, 16 turns, 1.5 min, $0.25", evidence.run_line(agent))
        self.assertNotIn("a plan", evidence.run_line(evidence.merge_results([attempt])))


if __name__ == "__main__":
    unittest.main()
