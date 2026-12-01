#!/usr/bin/env python3
"""Coverage report and gate for Kountr.

Reads the JSON that `xcrun xccov view --report --json <bundle>.xcresult` prints,
reports line coverage per layer, and fails when the logic layer drops below the
committed floor.

Views are reported but not gated: SwiftUI view bodies are covered by UI tests,
and a blended number would let untested logic hide behind them.

    xcrun xccov view --report --json TestResults.xcresult > coverage.json
    python3 scripts/coverage_gate.py coverage.json --floor scripts/coverage-floor.json
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

APP_TARGET = "Kountr.app"
ROOTS = ("Kount/", "Shared/", "KountWidget/")
LAYERS = (
    ("views", ("Kount/Views/",)),
    ("app", ("Kount/App/",)),
)
LOGIC = "logic"


def relative_path(path: str) -> str | None:
    """Repo-relative path of a source file, or None when it is outside the app."""
    for root in ROOTS:
        index = path.rfind("/" + root)
        if index != -1:
            return path[index + 1:]
    return None


def layer_of(path: str) -> str:
    for name, prefixes in LAYERS:
        if path.startswith(prefixes):
            return name
    return LOGIC


def summarize(report: dict) -> dict:
    """Return {"layers": {name: (covered, executable)}, "files": [(path, covered, executable)]}."""
    target = next((t for t in report.get("targets", []) if t.get("name") == APP_TARGET), None)
    if target is None:
        names = ", ".join(t.get("name", "?") for t in report.get("targets", []))
        raise ValueError(f"target {APP_TARGET} not in the coverage report (found: {names or 'none'})")

    layers = {LOGIC: [0, 0], "views": [0, 0], "app": [0, 0]}
    files = []
    for entry in target.get("files", []):
        path = relative_path(entry["path"])
        if path is None:
            continue
        covered, executable = entry["coveredLines"], entry["executableLines"]
        totals = layers[layer_of(path)]
        totals[0] += covered
        totals[1] += executable
        files.append((path, covered, executable))
    return {"layers": {k: tuple(v) for k, v in layers.items()}, "files": sorted(files)}


def percent(covered: int, executable: int) -> float:
    return 100.0 * covered / executable if executable else 0.0


def render(summary: dict, floor: float) -> str:
    lines = ["## Coverage", "", "| Layer | Lines | Coverage |", "|---|---|---|"]
    for name in (LOGIC, "views", "app"):
        covered, executable = summary["layers"][name]
        gated = f" (floor {floor:.1f}%)" if name == LOGIC else " (not gated)"
        lines.append(f"| {name}{gated} | {covered}/{executable} | {percent(covered, executable):.1f}% |")
    lines += ["", "<details><summary>Logic files</summary>", "", "| File | Lines | Coverage |", "|---|---|---|"]
    for path, covered, executable in summary["files"]:
        if layer_of(path) == LOGIC:
            lines.append(f"| `{path}` | {covered}/{executable} | {percent(covered, executable):.1f}% |")
    lines += ["", "</details>", ""]
    return "\n".join(lines)


def check(summary: dict, floor: float, base_floor: float | None) -> list[str]:
    """Return the list of failures; empty means the gate passes."""
    failures = []
    actual = percent(*summary["layers"][LOGIC])
    if actual < floor:
        failures.append(f"logic coverage {actual:.1f}% is below the floor of {floor:.1f}%")
    if base_floor is not None and floor < base_floor:
        failures.append(f"the floor was lowered from {base_floor:.1f}% to {floor:.1f}%; it may only go up")
    return failures


def read_floor(path: Path) -> float:
    return float(json.loads(path.read_text())["logic_line_coverage_floor"])


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("report", type=Path, help="xccov JSON report")
    parser.add_argument("--floor", type=Path, required=True, help="JSON file with the committed floor")
    parser.add_argument("--base-floor", type=Path, help="the floor file from the base branch, to stop it being lowered")
    parser.add_argument("--summary", type=Path, help="append the Markdown report here (e.g. $GITHUB_STEP_SUMMARY)")
    args = parser.parse_args(argv)

    summary = summarize(json.loads(args.report.read_text()))
    floor = read_floor(args.floor)
    base_floor = read_floor(args.base_floor) if args.base_floor and args.base_floor.exists() else None

    text = render(summary, floor)
    print(text)
    if args.summary:
        with args.summary.open("a") as handle:
            handle.write(text + "\n")

    failures = check(summary, floor, base_floor)
    for failure in failures:
        print(f"::error::{failure}")
    actual = percent(*summary["layers"][LOGIC])
    if not failures and actual >= floor + 2:
        print(f"::notice::logic coverage is {actual:.1f}%; the floor can be raised to {int(actual)}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
