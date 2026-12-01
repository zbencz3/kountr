import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import check_action_pins as pins  # noqa: E402

SHA = "3d3c42e5aac5ba805825da76410c181273ba90b1"


class UnpinnedTests(unittest.TestCase):
    def test_sha_pins_pass_with_or_without_a_comment(self):
        text = f"steps:\n  - uses: actions/checkout@{SHA} # v7\n  - uses: 'a/b@{SHA}'\n"
        self.assertEqual(pins.unpinned(text), [])

    def test_tags_branches_and_short_shas_fail(self):
        text = "  - uses: actions/checkout@v7\n    uses: a/b@main\n  - uses: a/b@3d3c42e\n"
        self.assertEqual(pins.unpinned(text), [(1, "actions/checkout@v7"), (2, "a/b@main"), (3, "a/b@3d3c42e")])

    def test_missing_ref_fails(self):
        self.assertEqual(pins.unpinned("  - uses: actions/checkout\n"), [(1, "actions/checkout")])

    def test_local_actions_and_other_keys_are_ignored(self):
        text = "  - uses: ./.github/actions/setup\n  - run: echo uses: a/b@v1\n  # uses: a/b@v1\n"
        self.assertEqual(pins.unpinned(text), [])

    def test_this_repo_is_clean(self):
        workflows = Path(__file__).resolve().parents[2] / ".github" / "workflows"
        for path in workflows.glob("*.y*ml"):
            self.assertEqual(pins.unpinned(path.read_text()), [], path.name)


if __name__ == "__main__":
    unittest.main()
