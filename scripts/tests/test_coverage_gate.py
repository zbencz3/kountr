import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import coverage_gate as gate  # noqa: E402


def report(*files, target="Kountr.app"):
    return {"targets": [{"name": target, "files": [
        {"path": f"/runner/work/kountr/kountr/{path}", "coveredLines": covered, "executableLines": executable}
        for path, covered, executable in files
    ]}]}


SAMPLE = report(
    ("Kount/Services/CSVService.swift", 90, 100),
    ("Shared/Models/TrackedEvent.swift", 30, 100),
    ("Kount/Views/SettingsView.swift", 0, 700),
    ("Kount/App/KountApp.swift", 50, 100),
)


class SummarizeTests(unittest.TestCase):
    def test_layers_are_split_so_views_do_not_dilute_logic(self):
        layers = gate.summarize(SAMPLE)["layers"]
        self.assertEqual(layers["logic"], (120, 200))
        self.assertEqual(layers["views"], (0, 700))
        self.assertEqual(layers["app"], (50, 100))

    def test_paths_are_made_repo_relative(self):
        paths = [path for path, _, _ in gate.summarize(SAMPLE)["files"]]
        self.assertIn("Shared/Models/TrackedEvent.swift", paths)

    def test_files_outside_the_app_are_ignored(self):
        summary = gate.summarize(report(("/Applications/Xcode.app/Generated.swift", 1, 99)))
        self.assertEqual(summary["layers"]["logic"], (0, 0))

    def test_missing_target_names_what_was_found(self):
        with self.assertRaises(ValueError) as caught:
            gate.summarize(report(target="Other.app"))
        self.assertIn("Other.app", str(caught.exception))


class CheckTests(unittest.TestCase):
    def setUp(self):
        self.summary = gate.summarize(SAMPLE)  # logic = 60.0%

    def test_passes_at_the_floor(self):
        self.assertEqual(gate.check(self.summary, 60.0, None), [])

    def test_fails_below_the_floor(self):
        failures = gate.check(self.summary, 61.0, None)
        self.assertEqual(len(failures), 1)
        self.assertIn("60.0%", failures[0])

    def test_fails_when_the_floor_is_lowered(self):
        failures = gate.check(self.summary, 50.0, 55.0)
        self.assertEqual(len(failures), 1)
        self.assertIn("only go up", failures[0])

    def test_raising_the_floor_is_allowed(self):
        self.assertEqual(gate.check(self.summary, 60.0, 55.0), [])

    def test_empty_layer_is_zero_not_a_crash(self):
        self.assertEqual(gate.percent(0, 0), 0.0)


class MainTests(unittest.TestCase):
    def run_main(self, floor, base_floor=None):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "report.json").write_text(json.dumps(SAMPLE))
            (root / "floor.json").write_text(json.dumps({"logic_line_coverage_floor": floor}))
            args = [str(root / "report.json"), "--floor", str(root / "floor.json"), "--summary", str(root / "out.md")]
            if base_floor is not None:
                (root / "base.json").write_text(json.dumps({"logic_line_coverage_floor": base_floor}))
                args += ["--base-floor", str(root / "base.json")]
            return gate.main(args), (root / "out.md").read_text()

    def test_exit_codes(self):
        self.assertEqual(self.run_main(60)[0], 0)
        self.assertEqual(self.run_main(70)[0], 1)
        self.assertEqual(self.run_main(50, base_floor=55)[0], 1)

    def test_summary_shows_every_layer_and_the_logic_files(self):
        _, text = self.run_main(60)
        self.assertIn("| logic (floor 60.0%) | 120/200 | 60.0% |", text)
        self.assertIn("views (not gated)", text)
        self.assertIn("`Kount/Services/CSVService.swift`", text)
        self.assertNotIn("SettingsView", text)

    def test_missing_base_floor_file_is_ignored(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "report.json").write_text(json.dumps(SAMPLE))
            (root / "floor.json").write_text(json.dumps({"logic_line_coverage_floor": 60}))
            code = gate.main([str(root / "report.json"), "--floor", str(root / "floor.json"),
                              "--base-floor", str(root / "absent.json")])
            self.assertEqual(code, 0)


if __name__ == "__main__":
    unittest.main()
