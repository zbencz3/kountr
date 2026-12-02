"""The queue of approved issues: nothing is dropped, oldest first, one at a time."""
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "pipeline"))
import agent_queue  # noqa: E402

GATE = (ROOT / ".github" / "workflows" / "gate-a.yml").read_text()


def job(name):
    start = GATE.index(f"\n  {name}:\n")
    following = re.search(r"\n  [a-z0-9_]+:\n", GATE[start + 1:])
    return GATE[start: start + 1 + following.start()] if following else GATE[start:]


def labeled(time, name="agent:queued"):
    return {"event": "labeled", "created_at": time, "label": {"name": name}}


class Repo:
    """A stand-in for the GitHub API: queued issues with the times they were labelled, and workflow runs."""

    def __init__(self, queued, runs=(), jobs=None, not_listed_yet=()):
        self.queued, self.runs, self.jobs, self.calls = dict(queued), list(runs), jobs or {}, []
        self.not_listed_yet = set(not_listed_yet)  # labelled a moment ago: the list by label has not caught up

    def __call__(self, path, pages=False):
        self.calls.append(path)
        if path.startswith("issues?"):
            return [{"number": number, "labels": [{"name": "agent:queued"}, {"name": "type:copy"}], "title": "never read"}
                    for number in self.queued if number not in self.not_listed_yet]
        if path.startswith("issues/") and "/events" in path:
            return self.queued[int(path.split("/")[1])]
        if path.startswith("issues/"):  # one issue, looked up directly: never behind
            number = int(path.split("/")[1])
            return {"number": number, "state": "open", "title": "never read",
                    "labels": [{"name": "agent:queued"}] if number in self.queued else [{"name": "type:copy"}]}
        if path.startswith("actions/workflows/"):
            return {"workflow_runs": self.runs}
        return {"jobs": self.jobs.get(int(path.split("/")[2]), [])}


def run(run_id, issue, status="in_progress"):
    return {"id": run_id, "display_title": f"Issue #{issue}", "status": status}


FROZEN = [{"name": agent_queue.FREEZE_JOB, "conclusion": "success"}]


class OrderTests(unittest.TestCase):
    def test_the_queue_is_ordered_by_when_each_issue_was_approved_not_by_number(self):
        repo = Repo({30: [labeled("2026-12-02T10:00:00Z")], 12: [labeled("2026-12-02T11:00:00Z")], 21: [labeled("2026-12-02T10:30:00Z")]})
        self.assertEqual(agent_queue.in_order(repo), [30, 21, 12])

    def test_an_issue_approved_again_joins_at_the_back(self):
        # Issue 5 was approved on Monday, ran and left the queue; approved again on Wednesday.
        events = [labeled("2026-11-30T09:00:00Z"), {"event": "unlabeled", "created_at": "2026-11-30T09:20:00Z", "label": {"name": "agent:queued"}},
                  labeled("2026-12-02T12:00:00Z")]
        repo = Repo({5: events, 20: [labeled("2026-12-02T11:00:00Z")]})
        self.assertEqual(agent_queue.in_order(repo), [20, 5])

    def test_other_labels_do_not_count_and_an_unreadable_time_goes_to_the_back(self):
        repo = Repo({7: [labeled("2026-12-01T00:00:00Z", "type:copy")], 9: [labeled("2026-12-02T10:00:00Z")], 8: []})
        self.assertEqual(agent_queue.in_order(repo), [9, 7, 8])

    def test_pull_requests_and_issues_without_the_label_are_not_in_the_queue(self):
        def fetch(path, pages=False):
            if path.startswith("issues?"):
                return [{"number": 3, "labels": [{"name": "agent:queued"}], "pull_request": {}},
                        {"number": 4, "labels": [{"name": "agent:go"}]},
                        {"number": "5", "labels": [{"name": "agent:queued"}]},
                        {"number": 6, "labels": [{"name": "agent:queued"}]}]
            return [labeled("2026-12-02T10:00:00Z")]
        self.assertEqual(agent_queue.in_order(fetch), [6])

    def test_the_queue_never_reads_a_title_or_a_body(self):
        source = (ROOT / "scripts" / "pipeline" / "agent_queue.py").read_text()
        for field in ('"title"', '"body"', "['title']", "['body']"):
            self.assertNotIn(field, source)


class TurnTests(unittest.TestCase):
    THREE = {10: [labeled("2026-12-02T10:00:00Z")], 11: [labeled("2026-12-02T10:00:05Z")], 12: [labeled("2026-12-02T10:00:09Z")]}

    def test_three_approvals_close_together_one_goes_and_two_wait_and_none_is_dropped(self):
        """What GitHub's own queue lost: the middle one of three."""
        repo = Repo(self.THREE)
        answers = {issue: agent_queue.turn(repo, issue, 100 + issue)[0] for issue in (10, 11, 12)}
        self.assertEqual(answers, {10: True, 11: False, 12: False})
        # The first run ends and takes its issue out of the queue; each run starts the one behind it.
        started = []
        while repo.queued:
            front = agent_queue.in_order(repo)[0]
            self.assertTrue(agent_queue.turn(repo, front, 500 + front)[0])
            started.append(front)
            del repo.queued[front]
            following = agent_queue.next_issue(repo, skip=front)
            self.assertEqual(following, agent_queue.in_order(repo)[0] if repo.queued else None)
        self.assertEqual(started, [10, 11, 12])

    def test_a_new_approval_never_moves_ahead_of_the_issue_being_worked_on(self):
        repo = Repo({20: [labeled("2026-12-02T10:00:00Z")]})
        self.assertTrue(agent_queue.turn(repo, 20, 1)[0])
        repo.queued[3] = [labeled("2026-12-02T10:05:00Z")]  # a lower number, approved later
        go, reason = agent_queue.turn(repo, 3, 2)
        self.assertFalse(go)
        self.assertIn("#20 is at the front", reason)
        self.assertIn("1 ahead", reason)

    def test_an_issue_that_is_not_queued_does_not_run(self):
        go, reason = agent_queue.turn(Repo({}), 9, 1)
        self.assertFalse(go)
        self.assertIn("not in the queue", reason)

    def test_a_label_added_a_moment_ago_counts_even_if_the_list_by_label_lags(self):
        """The redo of issue 37 was labelled and started at once; its run saw 'not in the queue' and the queue stood still."""
        repo = Repo({37: [labeled("2026-12-02T16:05:00Z")]}, not_listed_yet=[37])
        go, reason = agent_queue.turn(repo, 37, 1)
        self.assertTrue(go, reason)
        # It still waits its turn behind an issue that was queued earlier.
        behind = Repo({36: [labeled("2026-12-02T16:00:00Z")], 37: [labeled("2026-12-02T16:05:00Z")]}, not_listed_yet=[37])
        go, reason = agent_queue.turn(behind, 37, 1)
        self.assertFalse(go)
        self.assertIn("#36 is at the front", reason)
        # A closed issue, or a pull request, is not let in this way.
        def fetch(path, pages=False):
            if path.startswith("issues?"):
                return []
            return {"number": 37, "state": "closed", "labels": [{"name": "agent:queued"}]}
        self.assertFalse(agent_queue.turn(fetch, 37, 1)[0])

    def test_the_queue_is_not_read_through_github_s_label_filter(self):
        """Asked for "open issues labelled agent:queued", GitHub answered with nothing for minutes while issue 37 carried the label."""
        repo = Repo({37: [labeled("2026-12-02T16:05:00Z")]})
        self.assertEqual(agent_queue.in_order(repo), [37])
        listing = [call for call in repo.calls if call.startswith("issues?")]
        self.assertEqual(listing, ["issues?state=open&per_page=100"])

    def test_a_second_run_for_the_same_issue_steps_aside_for_the_older_one(self):
        queued = {10: [labeled("2026-12-02T10:00:00Z")]}
        repo = Repo(queued, runs=[run(50, 10), run(60, 10)], jobs={50: FROZEN, 60: FROZEN})
        self.assertTrue(agent_queue.turn(repo, 10, 50)[0])
        go, reason = agent_queue.turn(repo, 10, 60)
        self.assertFalse(go)
        self.assertIn("run 50 is already working", reason)

    def test_runs_that_cannot_be_working_on_it_do_not_hold_it_back(self):
        queued = {10: [labeled("2026-12-02T10:00:00Z")]}
        skipped = [{"name": agent_queue.FREEZE_JOB, "conclusion": "skipped"}]
        cases = {
            "another label started a run that froze nothing": Repo(queued, [run(40, 10)], {40: skipped}),
            "the older run has finished": Repo(queued, [run(40, 10, "completed")], {40: FROZEN}),
            "the other run is for another issue": Repo(queued, [run(40, 11)], {40: FROZEN}),
            "the other run is newer": Repo(queued, [run(70, 10)], {70: FROZEN}),
        }
        for why, repo in cases.items():
            self.assertTrue(agent_queue.turn(repo, 10, 60)[0], why)

    def test_next_skips_the_issue_whose_run_is_ending(self):
        repo = Repo({10: [labeled("2026-12-02T10:00:00Z")], 11: [labeled("2026-12-02T10:01:00Z")]})
        self.assertEqual(agent_queue.next_issue(repo, skip=10), 11)
        self.assertEqual(agent_queue.next_issue(repo), 10)
        self.assertIsNone(agent_queue.next_issue(Repo({10: []}), skip=10))


class WorkflowTests(unittest.TestCase):
    def test_the_agent_and_the_report_only_run_for_the_issue_at_the_front(self):
        for name in ("plan", "attempt1", "report", "next"):
            self.assertIn("needs.turn.outputs.go == 'true'", job(name), name)
        # A run that stepped aside must not report a failure or take the issue out of the queue.
        self.assertIn("needs: [freeze, turn, attempt1, attempt2, publish]", job("report"))

    def test_the_turn_job_can_only_read(self):
        turn = job("turn")
        self.assertNotIn("write", turn.split("steps:")[0])
        self.assertNotIn("secrets.", turn)
        self.assertNotIn("environment:", turn)
        self.assertIn("python3 -I scripts/pipeline/agent_queue.py turn", turn)
        self.assertIn('--run-id "$RUN_ID"', turn)

    def test_the_job_that_starts_the_next_run_holds_one_permission_and_one_number(self):
        nxt = job("next")
        self.assertEqual(re.findall(r"permissions:\n((?:      .+\n)+)", nxt), ["      actions: write\n"])
        self.assertNotIn("secrets.", nxt)
        self.assertNotIn("environment:", nxt)
        self.assertNotIn("checkout", nxt)
        self.assertNotIn("python3", nxt)
        self.assertIn('[[ "$NEXT" =~ ^[1-9][0-9]{0,8}$ ]]', nxt)
        self.assertLess(nxt.index('[[ "$NEXT" =~'), nxt.index("gh workflow run gate-a.yml"))
        self.assertIn("vars.AGENT_ENABLED == 'true'", nxt)

    def test_the_next_issue_is_worked_out_even_when_the_report_failed(self):
        report = job("report")
        step = report[report.index("- name: Who is next in the queue"):]
        self.assertIn("if: always()", step)
        self.assertIn('--skip "$ISSUE"', step)
        self.assertIn("labels/agent:queued", step)

    def test_a_run_the_queue_started_is_accepted_only_for_a_queued_issue(self):
        freeze = job("freeze")
        self.assertIn('[ "$SENDER" = "github-actions[bot]" ] && [[ "$labels" == *",agent:queued,"* ]]', freeze)
        self.assertIn('[ "$EVENT" = "workflow_dispatch" ] && [ "$SENDER" = "github-actions[bot]" ]', freeze)
        # A run started by hand joins the queue like an approval, and still needs the owner's frozen approval.
        dispatch = freeze[freeze.index('if [ "$EVENT" = "workflow_dispatch" ]; then\n            # A manual re-run'):freeze.index("          else\n            # The text comes from the event")]
        self.assertIn("scripts/pipeline/task.py", dispatch)
        self.assertIn('--add-label "agent:queued"', dispatch)
        self.assertNotIn("snapshot.py", dispatch)

    def test_both_ways_of_starting_put_the_issue_in_the_queue(self):
        freeze = job("freeze")
        split = freeze.index("          else\n            # The text comes from the event")
        by_hand, approval = freeze[:split], freeze[split:]
        self.assertEqual(by_hand.count('--add-label "agent:queued"'), 1)
        # The owner's approval (the agent:go label): frozen with snapshot.py, then queued.
        self.assertIn("scripts/pipeline/snapshot.py", approval)
        self.assertEqual(approval.count('gh issue edit "$ISSUE" --repo "$REPO" --add-label "agent:queued"'), 1)

    def test_the_names_the_script_relies_on_match_the_workflow(self):
        self.assertIn(f"name: {agent_queue.FREEZE_JOB}\n", GATE)
        self.assertTrue((ROOT / ".github" / "workflows" / agent_queue.WORKFLOW_FILE).exists())
        self.assertIn('run-name: "Issue #${{ github.event.issue.number || inputs.issue }}"', GATE)


if __name__ == "__main__":
    unittest.main()
