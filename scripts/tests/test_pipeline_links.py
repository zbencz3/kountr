"""Every comment the pipeline writes points at the live status page."""
import unittest
from pathlib import Path

WORKFLOWS = Path(__file__).resolve().parents[2] / ".github" / "workflows"


class StatusLinkTests(unittest.TestCase):
    def test_every_comment_the_pipeline_writes_points_at_the_live_page(self):
        import sys
        sys.path.insert(0, str(WORKFLOWS.parents[1] / "scripts" / "pipeline"))
        import evidence
        import links
        import triage
        self.assertEqual(links.STATUS_PAGE, "https://zbencz3.github.io/kountr/")
        checked = {"summary": "s", "type": "copy", "area": "ui", "size": "s", "questions": []}
        self.assertIn(links.STATUS_LINK, triage.comment(checked, {"status": "ready-for-gate", "risk": "low", "reasons": []}, {}))
        task = {"number": 5, "title": "t", "body": "b", "approved_by": "zbencz3", "sha256": "ab" * 32}
        self.assertIn(links.STATUS_LINK, evidence.pr_body(task, {}, [], [], [], "https://example.test/run"))
        self.assertIn(links.STATUS_LINK, evidence.failure_comment(task, {}, [], "why", "https://example.test/run", False))
        self.assertIn(f"[Live pipeline status]({links.STATUS_PAGE})", (WORKFLOWS / "gate-a.yml").read_text())
        self.assertIn(f"zbencz3.github.io/kountr", (WORKFLOWS.parents[1] / "README.md").read_text())


if __name__ == "__main__":
    unittest.main()
