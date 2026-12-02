"""An agent pull request that main has overtaken is made again from the new main."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "pipeline"))
import overtaken  # noqa: E402

REPO = "zbencz3/kountr"
BOT = {"login": "github-actions[bot]"}


def pull(number, ref, repo=REPO):
    return {"number": number, "title": "never used", "head": {"ref": ref, "repo": {"full_name": repo}}}


class World:
    """A small stand-in for the GitHub API."""

    def __init__(self, pulls, mergeable, issues=None, comments=None):
        self.pulls, self.mergeable = pulls, mergeable
        self.issues, self.comments = issues or {}, comments or {}
        self.waits = 0

    def fetch(self, path, pages=False):
        if path.startswith("pulls?"):
            return self.pulls
        if path.startswith("pulls/"):
            answers = self.mergeable[int(path.split("/")[1])]
            return {"mergeable": answers.pop(0) if len(answers) > 1 else answers[0]}
        number = int(path.split("/")[1].split("?")[0])
        if "/comments" in path:
            return self.comments.get(number, [])
        return self.issues.get(number, {"state": "open", "labels": [{"name": "agent:pr-open"}]})

    def wait(self, seconds):
        self.waits += 1

    def decide(self):
        return overtaken.decide(self.fetch, REPO, self.wait)


class DecideTests(unittest.TestCase):
    def test_a_conflicting_agent_pull_request_is_redone_and_a_fitting_one_is_left(self):
        """Issue 37's pull request conflicted in WhatsNew.json after issue 35's was merged."""
        world = World([pull(42, "agent/issue-37"), pull(44, "agent/issue-36")], {42: [False], 44: [True]})
        self.assertEqual(world.decide(), {"redo": [37], "give_up": [], "unknown": []})

    def test_only_the_agent_s_branches_in_this_repository_count(self):
        pulls = [pull(1, "fix/something"), pull(2, "agent/issue-9", repo="stranger/kountr"), pull(3, "agent/issue-9x"),
                 pull(4, "xagent/issue-9"), pull(5, "agent/issue-0"), {"number": 6, "head": None}]
        world = World(pulls, {n: [False] for n in range(1, 7)})
        self.assertEqual(world.decide(), {"redo": [], "give_up": [], "unknown": []})

    def test_github_s_answer_is_waited_for_and_an_unknown_one_changes_nothing(self):
        slow = World([pull(42, "agent/issue-37")], {42: [None, None, False]})
        self.assertEqual(slow.decide()["redo"], [37])
        self.assertEqual(slow.waits, 2)
        never = World([pull(42, "agent/issue-37")], {42: [None]})
        self.assertEqual(never.decide(), {"redo": [], "give_up": [], "unknown": [42]})

    def test_an_issue_already_waiting_for_the_agent_or_closed_is_left_alone(self):
        queued = World([pull(42, "agent/issue-37")], {42: [False]}, issues={37: {"state": "open", "labels": [{"name": "agent:queued"}]}})
        self.assertEqual(queued.decide()["redo"], [])
        closed = World([pull(42, "agent/issue-37")], {42: [False]}, issues={37: {"state": "closed", "labels": []}})
        self.assertEqual(closed.decide()["redo"], [])

    def test_after_three_redos_it_goes_to_a_person_once(self):
        mine = {"user": BOT, "body": overtaken.MARKER + "\n### Main moved on"}
        copied = {"user": {"login": "stranger"}, "body": overtaken.MARKER + " pretending"}
        twice = World([pull(42, "agent/issue-37")], {42: [False]}, comments={37: [mine, mine, copied, copied]})
        self.assertEqual(twice.decide()["redo"], [37])
        thrice = World([pull(42, "agent/issue-37")], {42: [False]}, comments={37: [mine, mine, mine]})
        self.assertEqual(thrice.decide(), {"redo": [], "give_up": [37], "unknown": []})
        told = World([pull(42, "agent/issue-37")], {42: [False]}, comments={37: [mine] * 3},
                     issues={37: {"state": "open", "labels": [{"name": "needs-human"}]}})
        self.assertEqual(told.decide()["give_up"], [])
        self.assertEqual(overtaken.MAX_REDOS, 3)


class WorkflowTests(unittest.TestCase):
    TEXT = (ROOT / ".github" / "workflows" / "redo.yml").read_text()
    FIND, ACT = TEXT.split("\n  act:\n")

    def test_the_job_that_reads_pull_requests_cannot_write(self):
        permissions = self.FIND.split("permissions:\n")[-1].split("outputs:")[0]
        self.assertNotIn("write", permissions)
        self.assertIn("python3 -I scripts/pipeline/overtaken.py", self.FIND)

    def test_the_job_that_acts_is_handed_numbers_and_checks_them(self):
        self.assertIn("issues: write", self.ACT)
        self.assertIn("actions: write", self.ACT)
        self.assertNotIn("checkout", self.ACT)
        self.assertNotIn("secrets.", self.TEXT)
        self.assertIn('[[ "$issue" =~ ^[1-9][0-9]{0,8}$ ]]', self.ACT)
        self.assertLess(self.ACT.index("=~"), self.ACT.index("gh issue comment"))
        self.assertNotIn("github.event", self.ACT)

    def test_it_goes_through_the_queue_and_the_kill_switch(self):
        self.assertEqual(self.TEXT.count("vars.AGENT_ENABLED == 'true'"), 2)
        self.assertIn('--add-label "agent:queued"', self.ACT)
        self.assertIn('gh workflow run gate-a.yml --repo "$REPO" --ref main -f issue="$issue"', self.ACT)
        self.assertIn(f"'{overtaken.MARKER}'", self.ACT)
        gate = (ROOT / ".github" / "workflows" / "gate-a.yml").read_text()
        # The run it starts is accepted only for an issue in the queue, and pushes over the old branch.
        self.assertIn('"$SENDER" = "github-actions[bot]" ] && [[ "$labels" == *",agent:queued,"* ]]', gate)
        self.assertIn('push --force origin "HEAD:refs/heads/$branch"', gate)


if __name__ == "__main__":
    unittest.main()
