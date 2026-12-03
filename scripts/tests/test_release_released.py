"""After a release, the issues whose change is in the build are told, by number, and labelled `released`."""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "release"))
import released  # noqa: E402

REPO = "zbencz3/kountr"


def answer(merged, *issues, repo=REPO):
    nodes = [{"number": number, "repository": {"nameWithOwner": repo}} for number in issues]
    return {"repository": {"pullRequest": {"merged": merged, "closingIssuesReferences": {"nodes": nodes}}}}


class MergedPullTests(unittest.TestCase):
    def test_pull_requests_come_from_github_s_merge_subjects_only(self):
        # The real first-parent subjects between build 26120101 and 26120201, plus lookalikes.
        subjects = ["Merge pull request #40 from zbencz3/fix/review-client-order", "Merge pull request #39 from zbencz3/agent/issue-35",
                    "fix: Merge pull request #99 from someone", "Merge branch 'main'", "Merge pull request #39 from zbencz3/agent/issue-35",
                    "Merge pull request #0 from x", "Merge pull request #22 from zbencz3/agent/issue-17"]
        self.assertEqual(released.merged_pulls(subjects), [40, 39, 22])


class ClosedIssueTests(unittest.TestCase):
    def test_only_merged_pull_requests_and_issues_in_this_repository_count(self):
        answers = [answer(True), answer(True, 35), answer(False, 99), answer(True, 17, 35), answer(True, 5, repo="stranger/kountr"),
                   {}, {"repository": None}, answer(True, "36")]
        self.assertEqual(released.closed_issues(answers, REPO), [35, 17])

    def test_the_first_release_has_nothing_to_compare_with(self):
        self.assertEqual(released.main(["--until", "HEAD", "--owner", "zbencz3", "--name", "kountr"]), 0)


class WorkflowTests(unittest.TestCase):
    TEXT = (ROOT / ".github" / "workflows" / "release.yml").read_text()
    JOB = TEXT[TEXT.index("\n  released:\n"):TEXT.index("\n  notes:\n")]

    def test_it_runs_after_the_tag_and_holds_no_apple_credential(self):
        self.assertIn("needs: [plan, tag]", self.JOB)
        self.assertNotIn("secrets.", self.JOB)
        self.assertNotIn("environment:", self.JOB)
        self.assertIn("issues: write", self.JOB)
        self.assertNotIn("contents: write", self.JOB)
        self.assertIn("previous_tag: ${{ steps.plan.outputs.previous_tag }}", self.TEXT)

    def test_it_writes_fixed_words_and_uses_checked_numbers(self):
        self.assertIn('[[ "$issue" =~ ^[1-9][0-9]{0,8}$ ]]', self.JOB)
        self.assertIn('[[ "$BUILD" =~ ^[0-9]{8}$ ]]', self.JOB)
        self.assertIn("'<!-- kountr:released -->'", self.JOB)
        self.assertIn('-f "labels[]=released"', self.JOB)
        for text in ("github.event", "title", "body"):
            self.assertNotIn(text, self.JOB.replace("--body-file", ""))

    def test_the_label_exists_in_the_pipeline_s_list(self):
        names = {label["name"] for label in json.loads((ROOT / "scripts" / "pipeline" / "labels.json").read_text())}
        self.assertIn("released", names)


if __name__ == "__main__":
    unittest.main()
