import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import ci_changes  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]


class NeedsBuildTests(unittest.TestCase):
    def test_pipeline_only_changes_skip_the_build(self):
        paths = ["docs/release.md", "README.md", "site/app.js", "scripts/pipeline/triage.py", "scripts/tests/test_x.py",
                 "scripts/release/asc.py", ".github/workflows/release.yml", ".github/workflows/gate-a.yml",
                 ".github/ISSUE_TEMPLATE/bug.yml", ".claude/skills/kountr-change/SKILL.md", "docs/LICENSE", "CLAUDE.md"]
        self.assertEqual(ci_changes.needs_build(paths), (False, []))

    def test_anything_in_the_app_means_build(self):
        for path in ("Kount/Views/SettingsView.swift", "KountWidget/KountWidget.swift", "Shared/Models/TrackedEvent.swift",
                     "KountTests/WhatsNewTests.swift", "KountUITests/ScreenshotTests.swift", "Kount/Resources/WhatsNew/2026-12-02-issue-35.json",
                     "Kount.xcodeproj/project.pbxproj", "project.yml", "Kount/Info.plist"):
            self.assertTrue(ci_changes.needs_build(["README.md", path])[0], path)

    def test_files_the_macos_jobs_run_mean_build(self):
        for path in (".github/workflows/ci.yml", "scripts/pipeline/verify.sh", "scripts/pipeline/screenshots.sh",
                     "scripts/coverage_gate.py", "scripts/coverage-floor.json", "scripts/find_simulator.py"):
            self.assertTrue(ci_changes.needs_build([path])[0], path)

    def test_a_file_nobody_listed_means_build(self):
        for path in ("Makefile", ".gitignore", "Package.swift", "NewFolder/thing.txt", "scripts/new_tool.py", ".github/dependabot.yml"):
            self.assertTrue(ci_changes.needs_build(["docs/release.md", path])[0], path)

    def test_one_app_file_among_many_others_is_enough_and_is_named(self):
        build, reasons = ci_changes.needs_build(["docs/a.md", "site/app.js", "Kount/Views/A.swift", "README.md"])
        self.assertTrue(build)
        self.assertEqual(reasons, ["Kount/Views/A.swift"])

    def test_no_changed_files_means_build(self):
        self.assertEqual(ci_changes.needs_build([]), (True, []))
        self.assertEqual(ci_changes.needs_build(["", ""]), (True, []))

    def test_lookalike_paths_do_not_skip(self):
        for path in ("docs.swift", "Kount/docs/readme.txt", "sitemap/app.js", "scripts/pipelines.py", "xdocs/a.txt"):
            self.assertTrue(ci_changes.needs_build([path])[0], path)

    def test_every_real_app_and_test_file_in_the_repository_means_build(self):
        for folder in ("Kount", "KountWidget", "Shared", "KountTests", "KountUITests"):
            for path in (ROOT / folder).rglob("*"):
                if path.is_file():
                    relative = str(path.relative_to(ROOT))
                    self.assertTrue(ci_changes.affects_app(relative), relative)


class CommandTests(unittest.TestCase):
    def run_main(self, data):
        import io
        from unittest import mock

        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "out"
            stdin = mock.Mock()
            stdin.buffer = io.BytesIO(data)
            with mock.patch.object(sys, "stdin", stdin):
                code = ci_changes.main(["--github-output", str(output)])
            return code, output.read_text()

    def test_the_command_reads_nul_separated_names(self):
        self.assertEqual(self.run_main(b"docs/a.md\0site/app.js\0"), (0, "build=false\n"))
        self.assertEqual(self.run_main(b"docs/a.md\0Kount/A.swift\0"), (0, "build=true\n"))
        self.assertEqual(self.run_main("docs/é x.md\0".encode()), (0, "build=false\n"))
        self.assertEqual(self.run_main(b""), (0, "build=true\n"))

    def test_the_workflow_takes_the_rule_from_the_base_branch_and_builds_when_it_cannot(self):
        workflow = (ROOT / ".github" / "workflows" / "ci.yml").read_text()
        self.assertIn("git show HEAD^1:scripts/ci_changes.py", workflow)
        self.assertIn("build=true", workflow)  # the fallbacks
        # The decision is made in a Linux job; the macOS jobs run unless it said "false" in so many words,
        # so a decision job that failed or was cancelled can never turn the required check into a skip.
        decide = workflow[workflow.index("\n  changes:\n"):workflow.index("\n  test:\n")]
        self.assertIn("runs-on: ubuntu-24.04", decide)
        self.assertIn("build: ${{ steps.changes.outputs.build }}", decide)
        self.assertEqual(workflow.count("needs.changes.outputs.build != 'false'"), 2)
        test = workflow[workflow.index("\n  test:\n"):workflow.index("\n  screenshots:\n")]
        self.assertIn("needs: changes\n", test)
        self.assertIn("if: always() && needs.changes.outputs.build != 'false'\n", test)
        self.assertNotIn("steps.changes", test)
        self.assertNotIn("outputs.build == 'true'", workflow)


if __name__ == "__main__":
    unittest.main()
