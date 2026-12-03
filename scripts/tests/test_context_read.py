"""Which product and project context the agent read, recorded from its session and shown in the pull request."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "pipeline"))
import agent_run  # noqa: E402
import evidence  # noqa: E402


def read(path):
    return {"type": "assistant", "message": {"content": [{"type": "tool_use", "name": "Read", "input": {"file_path": path}}]}}


def stream(*events):
    return "\n".join(json.dumps(event) for event in events) + "\n"


RESULT = {"type": "result", "subtype": "success", "is_error": False, "num_turns": 9, "total_cost_usd": 0.04, "result": "done"}


class TraceTests(unittest.TestCase):
    def test_tracing_is_opt_in_and_streams_events(self):
        plain = agent_run.claude_command("m", 40, 0.75)
        traced = agent_run.claude_command("m", 40, 0.75, trace=True)
        self.assertEqual(plain[plain.index("--output-format") + 1], "json")
        self.assertEqual(traced[traced.index("--output-format") + 1], "stream-json")
        self.assertIn("--verbose", traced)  # print mode needs it for stream output
        self.assertEqual([part for part in traced if part not in ("stream-json", "--verbose", "json")],
                         [part for part in plain if part not in ("stream-json", "--verbose", "json")])

    def test_the_final_result_is_read_from_a_stream(self):
        text = stream({"type": "system", "subtype": "init"}, read("CLAUDE.md"), RESULT)
        self.assertEqual(agent_run.parse_result(text)["num_turns"], 9)
        self.assertEqual(agent_run.summarize(agent_run.parse_result(text), "m")["ok"], True)

    def test_only_context_files_inside_the_checkout_are_recorded_in_first_read_order(self):
        with tempfile.TemporaryDirectory() as folder:
            events = agent_run.events_of(stream(
                read("docs/product/README.md"), read(f"{folder}/CLAUDE.md"), read("Kount/Views/SettingsView.swift"),
                read(".claude/skills/kountr-change/SKILL.md"), read("docs/product/README.md"), read("docs/product/words-and-copy.md"),
                read("/etc/passwd"), read("../outside/docs/product/x.md"), read("docs/agent-loop.md"),
                {"type": "assistant", "message": {"content": [{"type": "tool_use", "name": "Edit", "input": {"file_path": "docs/product/design.md"}}]}},
                {"type": "assistant", "message": "not a dict"}, {"type": "user"}, RESULT))
            self.assertEqual(agent_run.context_read(events, folder),
                             ["docs/product/README.md", "CLAUDE.md", ".claude/skills/kountr-change/SKILL.md", "docs/product/words-and-copy.md"])

    def test_a_read_that_failed_is_not_context(self):
        """In the eval replays of April's code the agent tried to read the change skill, which did not exist then;
        the record counted the attempt as context."""
        with tempfile.TemporaryDirectory() as folder:
            def call(identifier, path):
                return {"type": "assistant", "message": {"content": [{"type": "tool_use", "id": identifier, "name": "Read", "input": {"file_path": path}}]}}

            def result(identifier, error):
                return {"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": identifier, "is_error": error, "content": "x"}]}}

            events = agent_run.events_of(stream(call("t1", "CLAUDE.md"), result("t1", False),
                                                call("t2", ".claude/skills/kountr-change/SKILL.md"), result("t2", True),
                                                call("t3", "docs/product/README.md"), RESULT))
            self.assertEqual(agent_run.context_read(events, folder), ["CLAUDE.md", "docs/product/README.md"])

    def test_broken_stream_lines_are_skipped(self):
        self.assertEqual(len(agent_run.events_of('{"type": "system"}\nnot json\n[1, 2]\n{"type": "result"}\n')), 2)


class EvidenceTests(unittest.TestCase):
    def test_the_pull_request_shows_what_was_read_across_attempts(self):
        merged = evidence.merge_results([{"context_read": ["CLAUDE.md", "docs/product/README.md"]},
                                         {"context_read": ["docs/product/README.md", "docs/product/design.md", "../../etc/passwd", "Kount/App.swift"]}])
        self.assertEqual(merged["context_read"], ["CLAUDE.md", "docs/product/README.md", "docs/product/design.md"])
        section = evidence.context_section(merged)
        self.assertIn("## Context the agent read\n- `CLAUDE.md`\n- `docs/product/README.md`\n- `docs/product/design.md`", section)

    def test_none_read_is_said_and_not_recorded_is_left_out(self):
        self.assertIn("None of `CLAUDE.md`", evidence.context_section(evidence.merge_results([{"context_read": []}])))
        untraced = evidence.merge_results([{"num_turns": 3}])
        self.assertNotIn("context_read", untraced)
        self.assertEqual(evidence.context_section(untraced), "")

    def test_ci_traces_every_attempt(self):
        """The production call site: the attempt workflow passes --trace."""
        workflow = (ROOT / ".github" / "workflows" / "agent-attempt.yml").read_text()
        self.assertIn("agent_run.py --trace --prompt ../prompt.md", workflow)


if __name__ == "__main__":
    unittest.main()
