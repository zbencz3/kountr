"""tidy.yml's "Close the feature" step, run for real: its shell code against a fake gh and the real jq.

A string check passed on a version of this step that could never work (gh refuses --slurp with --jq). This
test runs the step itself, so a command gh or jq would reject fails here first.
"""
import json
import os
import shutil
import stat
import subprocess
import tempfile
import textwrap
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
STEP = "Close the feature when its last task is done"

# A stand-in for gh: answers from a scenario file, records what it was asked to do, and refuses the flag
# combinations the real gh refuses.
FAKE_GH = textwrap.dedent('''\
    #!/usr/bin/env python3
    import json, os, sys
    args = sys.argv[1:]
    scenario = json.load(open(os.environ["FAKE_SCENARIO"]))
    with open(os.environ["FAKE_LOG"], "a") as log:
        log.write(json.dumps(args) + "\\n")
    if "--slurp" in args and ("--jq" in args or "-q" in args):
        sys.stderr.write("the `--slurp` option is not supported with `--jq` or `--template`\\n"); sys.exit(1)
    def jq(value):
        if "--jq" in args:
            expression = args[args.index("--jq") + 1]
            assert expression == ".state", expression
            value = value["state"]
        print(value if isinstance(value, str) else json.dumps(value))
    if args[:1] == ["issue"]:
        sys.exit(0)
    endpoint = next(a for a in args if a.startswith("repos/"))
    if "-X" in args:
        sys.exit(0)
    if endpoint.endswith("/parent"):
        answer = scenario["parent"]
        if isinstance(answer, str):
            sys.stderr.write(answer + "\\n"); sys.exit(1)
        jq(answer); sys.exit(0)
    if "/sub_issues" in endpoint:
        print(json.dumps(scenario["pages"])); sys.exit(0)
    jq(scenario["feature"]); sys.exit(0)
''')


def step_script() -> str:
    lines = (ROOT / ".github" / "workflows" / "tidy.yml").read_text().splitlines()
    start = next(i for i, line in enumerate(lines) if line.strip() == f"- name: {STEP}")
    run = next(i for i in range(start, len(lines)) if lines[i].strip() == "run: |")
    body = []
    for line in lines[run + 1:]:
        if line.strip() and not line.startswith(" " * 10):
            break
        body.append(line[10:])
    return "\n".join(body) + "\n"


@unittest.skipUnless(shutil.which("jq") and shutil.which("bash"), "needs bash and jq")
class FeatureStepTests(unittest.TestCase):
    def run_step(self, scenario: dict) -> tuple[int, list[list[str]], str, str]:
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            gh = folder / "bin" / "gh"
            gh.parent.mkdir()
            gh.write_text(FAKE_GH)
            gh.chmod(gh.stat().st_mode | stat.S_IEXEC)
            (folder / "scenario.json").write_text(json.dumps(scenario))
            env = {**os.environ, "PATH": f"{gh.parent}:{os.environ['PATH']}", "FAKE_SCENARIO": str(folder / "scenario.json"),
                   "FAKE_LOG": str(folder / "log"), "REPO": "o/r", "ISSUE": "5", "RUNNER_TEMP": str(folder),
                   "GITHUB_STEP_SUMMARY": str(folder / "summary")}
            done = subprocess.run(["bash", "-e", "-c", step_script()], env=env, capture_output=True, text=True, timeout=30)
            log = [json.loads(line) for line in (folder / "log").read_text().splitlines()] if (folder / "log").exists() else []
            summary = (folder / "summary").read_text() if (folder / "summary").exists() else ""
            return done.returncode, log, summary, done.stdout + done.stderr

    @staticmethod
    def wrote(log):
        return [call for call in log if call[:2] == ["issue", "comment"] or "-X" in call]

    def test_the_last_task_done_closes_the_feature_with_a_comment(self):
        pages = [[{"state": "closed", "state_reason": "completed"}, {"state": "closed", "state_reason": "completed"}]]
        code, log, summary, output = self.run_step({"parent": {"number": 9}, "feature": {"state": "open"}, "pages": pages})
        self.assertEqual(code, 0, output)
        writes = self.wrote(log)
        self.assertEqual(writes[0][:3], ["issue", "comment", "9"])
        self.assertIn("repos/o/r/issues/9", writes[1])
        self.assertIn("state_reason=completed", writes[1])
        self.assertIn("Feature #9 closed: all 2 tasks done.", summary)

    def test_tasks_on_several_pages_are_all_counted(self):
        pages = [[{"state": "closed", "state_reason": "completed"}], [{"state": "open", "state_reason": None}]]
        code, log, summary, output = self.run_step({"parent": {"number": 9}, "feature": {"state": "open"}, "pages": pages})
        self.assertEqual(code, 0, output)
        self.assertEqual(self.wrote(log), [])
        self.assertIn("1 of 2 tasks not done", summary)

    def test_a_task_closed_as_not_planned_keeps_the_feature_open(self):
        pages = [[{"state": "closed", "state_reason": "completed"}, {"state": "closed", "state_reason": "not_planned"}]]
        code, log, _, output = self.run_step({"parent": {"number": 9}, "feature": {"state": "open"}, "pages": pages})
        self.assertEqual(code, 0, output)
        self.assertEqual(self.wrote(log), [])

    def test_no_feature_above_the_task_is_said_and_is_not_a_failure(self):
        code, log, summary, output = self.run_step({"parent": "gh: No parent issue found (HTTP 404)"})
        self.assertEqual(code, 0, output)
        self.assertEqual(self.wrote(log), [])
        self.assertIn("has no feature above it (GitHub answered: gh: No parent issue found (HTTP 404))", summary)

    def test_any_other_lookup_failure_fails_the_step_with_github_s_answer(self):
        code, log, _, output = self.run_step({"parent": "gh: Server Error (HTTP 502)"})
        self.assertNotEqual(code, 0)
        self.assertIn("could not look up the feature above #5: gh: Server Error (HTTP 502)", output)
        self.assertEqual(self.wrote(log), [])


if __name__ == "__main__":
    unittest.main()
