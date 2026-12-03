"""The owner's board follows the labels: every card's column comes from an issue's labels and state only."""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "pipeline"))
import board  # noqa: E402

WORKFLOWS = ROOT / ".github" / "workflows"


class ColumnTests(unittest.TestCase):
    def test_each_stage_of_an_issue_has_its_column(self):
        cases = [
            ([], "open", "", False, "Inbox"),
            (["type:copy"], "open", "", False, "Inbox"),
            (["triaged", "needs-info"], "open", "", False, "Triage"),
            (["triaged", "needs-human"], "open", "", False, "Triage"),
            (["triaged", "ready-for-gate"], "open", "", False, "Needs approval"),
            (["triaged", "ready-for-gate", "agent:go", "agent:queued"], "open", "", False, "Queued"),
            (["triaged", "ready-for-gate", "agent:go", "agent:queued"], "open", "", True, "Agent working"),
            (["agent:go", "agent:pr-open"], "open", "", False, "In review"),
            # Back in the queue for a revision or a redo, with its pull request still open.
            (["agent:go", "agent:pr-open", "agent:queued", "agent:revise"], "open", "", False, "Queued"),
            (["type:bug"], "closed", "completed", False, "Merged"),
            (["type:bug"], "closed", "not_planned", False, None),
            (["type:bug", "released"], "closed", "completed", False, "Released"),
        ]
        for labels, state, reason, working, expected in cases:
            self.assertEqual(board.column(labels, state, reason, working), expected, (labels, state, reason, working))
        self.assertLessEqual({case[-1] for case in cases} - {None}, set(board.COLUMNS))

    def test_the_labels_it_reads_are_the_pipeline_s(self):
        known = {label["name"] for label in json.loads((ROOT / "scripts" / "pipeline" / "labels.json").read_text())}
        source = (ROOT / "scripts" / "pipeline" / "board.py").read_text()
        for name in ("triaged", "needs-info", "needs-human", "ready-for-gate", "agent:go", "agent:queued", "agent:pr-open"):
            self.assertIn(name, known)
            self.assertIn(f'"{name}"', source)


class PlanTests(unittest.TestCase):
    def test_agent_runs_mark_their_issue_working_by_number_only(self):
        runs = [{"display_title": "Issue #36", "status": "in_progress"}, {"display_title": "Issue #37", "status": "completed"},
                {"display_title": "Issue #38 and something", "status": "in_progress"}, {"display_title": "Gate A and agent run", "status": "queued"}]
        self.assertEqual(board.working_issues(runs), {36})

    def test_pull_requests_and_malformed_items_get_no_card(self):
        issues = [
            {"number": 36, "node_id": "I_36", "state": "open", "labels": [{"name": "agent:queued"}], "title": "never read"},
            {"number": 45, "node_id": "PR_45", "state": "open", "labels": [], "pull_request": {}},
            {"number": "x", "node_id": "I_x", "state": "open", "labels": []},
            {"number": 35, "node_id": "I_35", "state": "closed", "state_reason": "completed", "labels": []},
            {"number": 34, "node_id": "I_34", "state": "closed", "state_reason": "not_planned", "labels": []},
        ]
        self.assertEqual(board.plan(issues, {36}), [(36, "I_36", "Agent working"), (35, "I_35", "Merged")])

    def test_titles_and_bodies_are_never_used(self):
        source = (ROOT / "scripts" / "pipeline" / "board.py").read_text().split('"""', 2)[2]
        for access in ('issue.get("title")', 'issue["title"]', 'issue.get("body")', 'issue["body"]'):
            self.assertNotIn(access, source)
        # The only title the script compares is the project's, to find the board.
        self.assertEqual(source.count('"title"'), 1)
        self.assertIn('item.get("title") == project_title', source)


class WorkflowTests(unittest.TestCase):
    TEXT = (WORKFLOWS / "board.yml").read_text()

    def test_it_holds_only_the_project_token_and_does_nothing_without_it(self):
        self.assertIn("GH_TOKEN: ${{ secrets.PROJECT_TOKEN }}", self.TEXT)
        self.assertEqual(self.TEXT.count("secrets."), 1)
        self.assertIn("permissions:\n      contents: read\n", self.TEXT)
        self.assertNotIn(": write", self.TEXT)
        self.assertIn('if [ -z "$GH_TOKEN" ]; then', self.TEXT)
        self.assertEqual(self.TEXT.count("if: steps.token.outputs.ready == 'true'"), 2)

    def test_it_runs_after_the_workflows_that_change_labels(self):
        for name in ("Triage", "Gate A and agent run", "Tidy a closed issue"):
            self.assertIn(f'"{name}"', self.TEXT)
            self.assertTrue(any(path.read_text().startswith(f"name: {name}\n") for path in WORKFLOWS.glob("*.yml")), name)
        self.assertIn("schedule:", self.TEXT)
        self.assertNotIn("github.event.issue.title", self.TEXT)


if __name__ == "__main__":
    unittest.main()
