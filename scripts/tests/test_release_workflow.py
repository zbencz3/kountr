import re
import unittest
from pathlib import Path

WORKFLOWS = Path(__file__).resolve().parents[2] / ".github" / "workflows"


def run_scripts(text):
    """The shell script of every `run:` step, with the line it starts on."""
    lines = text.splitlines()
    scripts = []
    for index, line in enumerate(lines):
        match = re.match(r"^(\s*)(?:- )?run: (.*)$", line)
        if not match:
            continue
        indent = len(match.group(1))
        body = [] if match.group(2).strip() in ("|", ">") else [match.group(2)]
        for following in lines[index + 1 :]:
            if following.strip() and len(following) - len(following.lstrip()) <= indent:
                break
            body.append(following)
        scripts.append((index + 1, "\n".join(body)))
    return scripts


class WorkflowShellTests(unittest.TestCase):
    def test_the_helper_finds_single_and_multi_line_scripts(self):
        text = "steps:\n  - name: a\n    run: echo one\n  - name: b\n    run: |\n      set -e\n      echo two | tee x\n  - name: c\n"
        self.assertEqual(run_scripts(text), [(3, "echo one"), (5, "      set -e\n      echo two | tee x")])

    def test_a_pipe_never_hides_a_failed_command(self):
        """Without pipefail a step takes the exit status of the last command in a pipe, such as tee."""
        for path in sorted(WORKFLOWS.glob("*.yml")):
            for line, script in run_scripts(path.read_text()):
                code = "\n".join(l for l in script.splitlines() if not l.strip().startswith("#"))
                pipes_into_a_writer = re.search(r"\|\s*tee\b", code)
                if pipes_into_a_writer:
                    self.assertIn("set -o pipefail", code, f"{path.name}:{line} pipes into tee without pipefail")

    def test_no_expression_is_pasted_into_a_script(self):
        """Values reach a script through env, never by interpolation, so text can never become code."""
        for path in sorted(WORKFLOWS.glob("*.yml")):
            for line, script in run_scripts(path.read_text()):
                self.assertNotIn("${{", script, f"{path.name}:{line} interpolates an expression into a script")


if __name__ == "__main__":
    unittest.main()
