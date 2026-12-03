"""One What's New file per change: the fast check the pipeline runs before the build."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "pipeline"))
import whats_new  # noqa: E402


class Repo:
    def __init__(self):
        self.directory = tempfile.TemporaryDirectory()
        self.root = Path(self.directory.name)
        (self.root / whats_new.FOLDER).mkdir(parents=True)

    def entry(self, name, date="2026-12-02", title="Friendlier empty list", detail="It says what to do next.", issue=None, raw=None):
        body = {"date": date, "title": title, "detail": detail}
        if issue is not None:
            body["issue"] = issue
        (self.root / whats_new.FOLDER / name).write_text(raw if raw is not None else json.dumps(body))

    def problems(self):
        return whats_new.problems(self.root)


class NameTests(unittest.TestCase):
    def test_a_name_is_a_day_and_an_issue_or_a_slug(self):
        self.assertEqual(whats_new.parse_name("2026-12-02-issue-35.json"), ("2026-12-02", 35))
        self.assertEqual(whats_new.parse_name("2026-12-01-release-pipeline.json"), ("2026-12-01", None))
        for bad in ("WhatsNew.json", "2026-12-02.json", "2026-12-02-issue-.json", "2026-12-02-issue-035.json",
                    "2026-12-02-issue-abc.json", "2026-12-02-issue-35-again.json", "2026-12-02-Whats-New.json",
                    "2026-12-02-whats_new.json", "2026-12-02--double.json", "2026-12-02-ab.json", "2026-02-30-leap.json",
                    "2026-12-02-issue-35.txt", "2026-12-02-" + "a" * 41 + ".json"):
            self.assertIsNone(whats_new.parse_name(bad), bad)

    def test_the_rule_is_the_one_the_app_s_tests_use(self):
        """Two implementations of one rule: the same names must be refused by both."""
        swift = (ROOT / "KountTests" / "WhatsNewTests.swift").read_text()
        for name in ("2026-12-02-issue-035.json", "2026-12-02-issue-abc.json", "2026-12-02-whats_new.json", "2026-12-02-ab.json"):
            self.assertIn(f'"{name}"', swift)
            self.assertIsNone(whats_new.parse_name(name))
        app = (ROOT / "Kount" / "Utilities" / "WhatsNew.swift").read_text()
        self.assertIn("static let slugLength = 3...40", app)
        self.assertEqual((whats_new.SLUG_LENGTH.start, whats_new.SLUG_LENGTH.stop - 1), (3, 40))
        self.assertIn(f"static let maxTitleLength = {whats_new.MAX_TITLE}", app)
        self.assertIn(f"static let maxDetailLength = {whats_new.MAX_DETAIL}", app)


class ProblemsTests(unittest.TestCase):
    def setUp(self):
        self.repo = Repo()
        self.addCleanup(self.repo.directory.cleanup)

    def test_well_formed_files_have_no_problems(self):
        self.repo.entry("2026-12-02-issue-35.json", issue=35)
        self.repo.entry("2026-12-01-release-pipeline.json", date="2026-12-01", title="Built by the release pipeline")
        self.assertEqual(self.repo.problems(), [])

    def test_the_old_single_file_is_refused_with_what_to_do_instead(self):
        """An entry added to the old file would be silently left out of the app."""
        self.repo.entry("2026-12-02-issue-35.json", issue=35)
        (self.repo.root / whats_new.OLD_FILE).write_text("[]")
        found = self.repo.problems()
        self.assertEqual(len(found), 1)
        self.assertIn("its own file in Kount/Resources/WhatsNew/", found[0])

    def test_each_kind_of_mistake_is_named(self):
        cases = {
            "notes.json": ({}, "the name must be"),
            "2026-12-02-issue-36.json": ({"issue": 35}, "the name says date 2026-12-02, issue 36"),
            "2026-12-03-issue-35.json": ({"issue": 35}, "the name says date 2026-12-03"),
            "2026-12-02-some-slug.json": ({"issue": 35}, "issue none; the entry says date 2026-12-02, issue 35"),
            "2026-12-02-issue-40.json": ({}, "the name says date 2026-12-02, issue 40"),
            "2026-12-02-long-title.json": ({"title": "t" * 61}, "title at most 60"),
            "2026-12-02-long-detail.json": ({"detail": "d" * 201}, "detail at most 200"),
            "2026-12-02-blank.json": ({"title": "  "}, "needs a title and a detail"),
            "2026-12-02-a-list.json": ({"raw": "[]"}, "one entry (a JSON object), not a list"),
            "2026-12-02-broken.json": ({"raw": "{"}, "not valid JSON"),
        }
        for name, (fields, expected) in cases.items():
            repo = Repo()
            self.addCleanup(repo.directory.cleanup)
            repo.entry(name, **fields)
            found = repo.problems()
            self.assertEqual(len(found), 1, (name, found))
            self.assertIn(expected, found[0], name)

    def test_the_same_entry_in_two_files_and_an_empty_folder_are_problems(self):
        self.repo.entry("2026-12-02-first.json")
        self.repo.entry("2026-12-02-second.json")
        self.assertIn("the same title on the same day as 2026-12-02-first.json", self.repo.problems()[0])
        empty = Repo()
        self.addCleanup(empty.directory.cleanup)
        self.assertEqual(empty.problems(), ["Kount/Resources/WhatsNew/ has no entry files"])


class RepositoryTests(unittest.TestCase):
    def test_this_repository_s_entries_pass(self):
        self.assertEqual(whats_new.problems(ROOT), [])

    def test_verify_runs_the_checker_from_its_own_folder_not_from_the_checked_one(self):
        verify = (ROOT / "scripts" / "pipeline" / "verify.sh").read_text()
        self.assertIn('python3 -I "$HERE/whats_new.py" --repo "$PWD"', verify)
        self.assertLess(verify.index('HERE="$(cd "$(dirname "$0")" && pwd)"'), verify.index('cd "${REPO:-'))

    def test_everything_that_tells_the_agent_what_to_do_names_the_folder(self):
        for path in ("CLAUDE.md", ".claude/skills/kountr-change/SKILL.md", "scripts/pipeline/task.py", "docs/product/words-and-copy.md"):
            text = (ROOT / path).read_text()
            self.assertIn("Kount/Resources/WhatsNew/", text, path)
            self.assertNotIn("WhatsNew.json", text, path)


if __name__ == "__main__":
    unittest.main()
