import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "pipeline"))
import evidence  # noqa: E402
import screens  # noqa: E402

PNG = screens.PNG
WORKFLOWS = Path(__file__).resolve().parents[2] / ".github" / "workflows"


class Folder:
    def __init__(self):
        self.directory = tempfile.TemporaryDirectory()
        self.root = Path(self.directory.name)
        for name in ("before", "after"):
            (self.root / name).mkdir()

    def png(self, side, name, payload=b"pixels"):
        (self.root / side / name).write_bytes(PNG + payload)

    def collect(self):
        return screens.collect(self.root / "before", self.root / "after", self.root / "out", "zbencz3/kountr", "agent-screenshots", 12, 99)


class CollectTests(unittest.TestCase):
    def setUp(self):
        self.folder = Folder()
        self.addCleanup(self.folder.directory.cleanup)

    def test_pictures_are_paired_by_name_and_compared(self):
        self.folder.png("before", "01-event-list.png")
        self.folder.png("after", "01-event-list.png")
        self.folder.png("before", "02-settings.png", b"old")
        self.folder.png("after", "02-settings.png", b"new")
        self.folder.png("after", "04-new-screen.png")
        result = self.folder.collect()
        base = "https://raw.githubusercontent.com/zbencz3/kountr/agent-screenshots/issue-12/run-99"
        self.assertEqual(result, [
            {"name": "01-event-list", "after": f"{base}/after/01-event-list.png", "before": f"{base}/before/01-event-list.png", "changed": False},
            {"name": "02-settings", "after": f"{base}/after/02-settings.png", "before": f"{base}/before/02-settings.png", "changed": True},
            {"name": "04-new-screen", "after": f"{base}/after/04-new-screen.png", "before": None, "changed": True},
        ])
        stored = sorted(str(p.relative_to(self.folder.root / "out")) for p in (self.folder.root / "out").rglob("*.png"))
        self.assertEqual(stored, ["issue-12/run-99/after/01-event-list.png", "issue-12/run-99/after/02-settings.png",
                                  "issue-12/run-99/after/04-new-screen.png", "issue-12/run-99/before/01-event-list.png",
                                  "issue-12/run-99/before/02-settings.png"])

    def test_files_that_are_not_plain_pngs_are_left_out(self):
        after = self.folder.root / "after"
        (after / "script.png").write_bytes(b"<html><script>alert(1)</script>")      # not a PNG
        (after / "page.html").write_bytes(PNG + b"x")                                # not a .png name
        (after / "a b.png").write_bytes(PNG + b"x")                                  # a name with a space
        (after / ".hidden.png").write_bytes(PNG + b"x")                              # a hidden file
        (after / "huge.png").write_bytes(PNG + b"0" * (screens.MAX_BYTES + 1))       # too large
        (after / "tiny.png").write_bytes(b"\x89P")                                   # shorter than the PNG signature
        os.symlink("/etc/hosts", after / "link.png")                                 # a symbolic link
        (after / "nested.png").mkdir()                                               # a directory
        self.folder.png("after", "ok.png")
        self.assertEqual([screen["name"] for screen in self.folder.collect()], ["ok"])

    def test_the_number_of_pictures_is_capped(self):
        for index in range(screens.MAX_FILES + 5):
            self.folder.png("after", f"{index:02d}.png")
        self.assertEqual(len(self.folder.collect()), screens.MAX_FILES)

    def test_no_pictures_means_an_empty_list_and_no_folder(self):
        self.assertEqual(self.folder.collect(), [])
        self.assertFalse((self.folder.root / "out").exists())
        self.assertEqual(screens.collect(None, None, self.folder.root / "out", "a/b", "c", 1, 2), [])

    def test_the_command_refuses_odd_repository_or_branch_names(self):
        base = ["--out", str(self.folder.root / "out"), "--issue", "12", "--run", "99", "--json-out", str(self.folder.root / "s.json")]
        self.assertEqual(screens.main([*base, "--repo", "zbencz3/kountr", "--branch", "agent-screenshots"]), 0)
        self.assertEqual(json.loads((self.folder.root / "s.json").read_text()), [])
        self.assertEqual(screens.main([*base, "--repo", "evil.example/x/y", "--branch", "agent-screenshots"]), 1)
        self.assertEqual(screens.main([*base, "--repo", "zbencz3/kountr", "--branch", "main/../x"]), 1)


class SectionTests(unittest.TestCase):
    BASE = "https://raw.githubusercontent.com/zbencz3/kountr/agent-screenshots/issue-12/run-99"

    def screen(self, **changes):
        entry = {"name": "02-settings", "after": f"{self.BASE}/after/02-settings.png", "before": f"{self.BASE}/before/02-settings.png", "changed": True}
        entry.update(changes)
        return entry

    def test_screens_are_shown_side_by_side_and_counted(self):
        same = self.screen(name="01-event-list", after=f"{self.BASE}/after/01-event-list.png", before=f"{self.BASE}/before/01-event-list.png", changed=False)
        text = evidence.screens_section([same, self.screen()])
        self.assertIn("1 of 2 screens look different from `main`", text)
        self.assertIn("the agent's own report", text)
        self.assertIn(f'| `02-settings` (changed) | <img src="{self.BASE}/before/02-settings.png" width="240" alt="02-settings before"> | '
                      f'<img src="{self.BASE}/after/02-settings.png" width="240" alt="02-settings after"> |', text)
        self.assertIn("`01-event-list` (same)", text)

    def test_a_screen_that_did_not_exist_before_says_so(self):
        self.assertIn("(new screen)", evidence.screens_section([self.screen(before=None)]))

    def test_only_pictures_stored_by_the_pipeline_are_shown(self):
        for bad in (self.screen(after="https://evil.example/track.png"),
                    self.screen(after=self.BASE + "/after/02-settings.png?x=1"),
                    self.screen(before="https://raw.githubusercontent.com/zbencz3/kountr/main/README.md"),
                    self.screen(after=self.BASE + '/after/a.png" onerror="x'),
                    self.screen(name=""), "garbage"):
            self.assertEqual(evidence.screens_section([bad]), "", bad)
        self.assertEqual(evidence.screens_section(None), "")

    def test_a_hostile_name_cannot_carry_markup(self):
        text = evidence.screens_section([self.screen(name='x"><script>alert(1)</script>')])
        self.assertNotIn("<script>", text)
        self.assertIn("`xscriptalert1script`", text)

    def test_the_pull_request_has_the_section_only_when_there_are_pictures(self):
        task = {"number": 12, "title": "T", "sha256": "ab" * 32, "approved_by": "zbencz3"}
        with_pictures = evidence.pr_body(task, evidence.merge_results([]), [], [], [], "u", [self.screen()])
        without = evidence.pr_body(task, evidence.merge_results([]), [], [], [], "u", [])
        self.assertIn("## Screens", with_pictures)
        self.assertLess(with_pictures.index("## Screens"), with_pictures.index("## Where a reviewer should look"))
        self.assertNotIn("## Screens", without)
        self.assertIn("## Where a reviewer should look", without)


class WorkflowTests(unittest.TestCase):
    def test_pictures_are_taken_in_the_job_without_secrets_and_never_fail_it(self):
        attempt = (WORKFLOWS / "agent-attempt.yml").read_text()
        check = attempt[attempt.index("  check:\n"):]
        step = check[check.index("Capture the screens"):check.index("- name: Result")]
        self.assertIn("continue-on-error: true", step)
        self.assertIn("steps.checks.outputs.state == 'passed'", step)
        self.assertIn('--repo "$PWD/work"', step)
        self.assertIn('--repo "$PWD/pipeline"', step)
        self.assertNotIn("secrets.", check)

    def test_pictures_go_to_their_own_branch_and_never_to_main(self):
        gate = (WORKFLOWS / "gate-a.yml").read_text()
        step = gate[gate.index("Store the before and after pictures"):gate.index("- name: Write the pull request text")]
        self.assertIn("SCREENS_BRANCH: agent-screenshots", step)
        self.assertIn('"HEAD:refs/heads/$SCREENS_BRANCH"', step)
        self.assertIn("continue-on-error: true", step)
        self.assertNotIn("refs/heads/main", step)
        self.assertIn("python3 -I pipeline/scripts/pipeline/screens.py", step)


if __name__ == "__main__":
    unittest.main()
