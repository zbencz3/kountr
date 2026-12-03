"""docs/safety-model.md makes claims about the workflows; these tests hold the workflows to them."""
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
WORKFLOWS = ROOT / ".github" / "workflows"
DOC = (ROOT / "docs" / "safety-model.md").read_text()
sys.path.insert(0, str(ROOT / "scripts" / "pipeline"))
import agent_run  # noqa: E402
import protected_paths  # noqa: E402


def job(file: str, name: str) -> str:
    """The text of one job in a workflow file, up to the next job."""
    text = (WORKFLOWS / file).read_text()
    start = text.index(f"\n  {name}:\n")
    following = [match.start() for match in re.finditer(r"\n  [a-z0-9-]+:\n", text) if match.start() > start]
    return text[start:following[0]] if following else text[start:]


class WhoHoldsWhatTests(unittest.TestCase):
    def test_the_job_that_runs_the_agent_s_code_holds_no_secret(self):
        check = job("agent-attempt.yml", "check")
        self.assertNotIn("secrets.", check)
        self.assertNotIn("environment:", check)

    def test_the_agent_has_file_tools_only(self):
        self.assertEqual(set(agent_run.TOOLS), {"Read", "Glob", "Grep", "Edit", "Write"})
        command = agent_run.claude_command("model", 40, 1.0)
        self.assertIn("--strict-mcp-config", command)
        self.assertIn("--restricted", command)

    def test_the_release_build_never_sees_issue_or_pull_request_text(self):
        build = job("release.yml", "build")
        for text in ("github.event.issue", "github.event.pull_request", "github.event.comment", "head_commit.message"):
            self.assertNotIn(text, build)

    def test_the_jobs_that_hold_the_model_key_cannot_write(self):
        for file, name in (("agent-attempt.yml", "agent"), ("gate-a.yml", "plan")):
            lines = job(file, name).split("\n    permissions:\n")[1].splitlines()
            granted = [line.strip() for line in lines[: next(i for i, line in enumerate(lines) if not line.startswith("      "))]]
            self.assertTrue(granted, f"{file}:{name} names no permissions")
            self.assertTrue(all(line.endswith(": read") for line in granted), f"{file}:{name}: {granted}")

    def test_the_publish_job_never_builds_or_runs_the_patch(self):
        publish = job("gate-a.yml", "publish")
        for runner in ("xcodebuild", "verify.sh", "swift build", "bash work", "python3 work"):
            self.assertNotIn(runner, publish)


class ClaimsTests(unittest.TestCase):
    def test_every_protected_area_the_code_knows_is_named_in_the_document(self):
        named = {
            "purchases": "Purchases", "app lock": "App lock", "data models (CloudKit schema)": "Data models",
            "signing and capabilities": "Signing and capabilities", "project definition and signing": "project.yml",
            "the pipeline's workflows and forms": "The pipeline itself", "the pipeline's code": "The pipeline itself",
            "the pipeline's status page": "The pipeline itself", "the agent's own rules": "The agent's own rules",
            "license": "Licence", "dependencies": "dependencies", "repository configuration": "repository configuration",
        }
        self.assertEqual(set(protected_paths.PROTECTED.values()), set(named))
        for phrase in named.values():
            self.assertIn(phrase, DOC)

    def test_the_numbers_in_the_document_are_the_code_s(self):
        self.assertIn(f"**More than {protected_paths.MAX_FILES} files**", DOC)
        self.assertIn("$1.00 per run by default (`AGENT_BUDGET_USD`)", DOC)
        self.assertIn("vars.AGENT_BUDGET_USD || '1.00'", (WORKFLOWS / "gate-a.yml").read_text())
        self.assertIn("40 turns", DOC)
        self.assertIn('parser.add_argument("--max-turns", type=int, default=40)', (ROOT / "scripts" / "pipeline" / "agent_run.py").read_text())
        self.assertIn("--timeout 1200", (WORKFLOWS / "agent-attempt.yml").read_text())
        self.assertIn("20 minutes per attempt", DOC)

    def test_the_kill_switch_stops_every_agent_workflow(self):
        self.assertIn("gh variable set AGENT_ENABLED --body false", DOC)
        for name in ("triage.yml", "gate-a.yml", "review.yml"):
            self.assertIn("vars.AGENT_ENABLED == 'true'", (WORKFLOWS / name).read_text(), name)

    def test_the_known_gaps_are_still_listed(self):
        gaps = DOC.split("## Known gaps")[1]
        for gap in ("No network limits", "One model key", "not calibrated"):
            self.assertIn(gap, gaps)
        # The merge rule left the gaps on 2026-12-03, when the ruleset was added; it is described as enforced.
        self.assertNotIn("not yet a GitHub rule", gaps)
        rule = DOC.split("## The merge rule")[1].split("## How untrusted text is handled")[0]
        for fact in ("main: an approval for every change", "one\napproving review", "can neither approve nor bypass"):
            self.assertIn(fact, rule)


if __name__ == "__main__":
    unittest.main()
