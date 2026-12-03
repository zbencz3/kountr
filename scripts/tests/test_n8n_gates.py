"""The n8n gate workflows (docs/n8n/): the safety properties docs/n8n-gates.md promises, pinned on the exports."""
import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FOLDER = ROOT / "docs" / "n8n"


def load(name: str) -> dict:
    return json.loads((FOLDER / name).read_text())


WATCH = load("kountr-gates-watch.json")
DECIDE = load("kountr-gates-decide.json")
BOTH = (WATCH, DECIDE)


def nodes(workflow: dict) -> dict:
    return {node["name"]: node for node in workflow["nodes"]}


def after(workflow: dict, name: str) -> list[list[str]]:
    """The names each output of a node leads to."""
    outputs = workflow["connections"].get(name, {}).get("main", [])
    return [[link["node"] for link in output] for output in outputs]


def upstream(workflow: dict, name: str) -> set[str]:
    """Every node that runs before `name` on some path."""
    parents = {source for source, links in workflow["connections"].items()
               for output in links.get("main", []) for link in output if link["node"] == name}
    found = set(parents)
    for parent in parents:
        found |= upstream(workflow, parent)
    return found


class NoModelTests(unittest.TestCase):
    def test_no_ai_or_agent_node_runs_in_either_workflow(self):
        for workflow in BOTH:
            for node in workflow["nodes"]:
                self.assertNotRegex(node["type"], r"langchain|openAi|anthropic|\.agent|\.ai[A-Z]", node["name"])


class SwitchTests(unittest.TestCase):
    def test_both_read_the_switch_right_after_their_trigger(self):
        self.assertEqual(after(WATCH, "Every 2 minutes"), [["Read the switch"]])
        self.assertEqual(after(DECIDE, "Kountr gates form"), [["Read the switch"]])
        for workflow in BOTH:
            url = nodes(workflow)["Read the switch"]["parameters"]["url"]
            self.assertTrue(url.endswith("/repos/zbencz3/kountr/actions/variables/N8N_GATES"))

    def test_only_the_word_on_lets_them_continue(self):
        gate = nodes(WATCH)["Only when switched on"]["parameters"]["jsCode"]
        self.assertIn("=== 'on'", gate)
        self.assertIn("return on ? [{ json: { on: true } }] : [];", gate)
        decide = nodes(DECIDE)["Decide"]["parameters"]["jsCode"]
        self.assertIn("=== 'on'", decide)
        self.assertLess(decide.index("=== 'on'"), decide.index("act: true"))


class CredentialTests(unittest.TestCase):
    def test_the_github_credential_is_the_only_one(self):
        for workflow in BOTH:
            for node in workflow["nodes"]:
                self.assertLessEqual(set(node.get("credentials", {})), {"githubApi"}, node["name"])

    def test_github_requests_stay_on_this_repository(self):
        for workflow in BOTH:
            for node in workflow["nodes"]:
                url = node["parameters"].get("url", "")
                if node.get("credentials"):
                    self.assertTrue(
                        url == "https://api.github.com/graphql" or "api.github.com/repos/zbencz3/kountr/" in url
                        or url == "={{ $json.url }}", (node["name"], url))

    def test_the_environment_is_read_only_for_the_push_address(self):
        for workflow in BOTH:
            text = json.dumps(workflow)
            self.assertEqual(set(re.findall(r"\$env\.([A-Z_]+)", text)), {"BZAP_URL"} if workflow is WATCH else set())
            self.assertNotIn("bzap-server", text)  # the address itself is never in the workflow

    def test_the_push_node_carries_no_github_credential(self):
        push = nodes(WATCH)["Push to the owner's phone"]
        self.assertNotIn("credentials", push)
        self.assertEqual(push["parameters"]["url"], "={{ $env.BZAP_URL }}")


class TextTests(unittest.TestCase):
    def test_waiting_runs_are_reduced_to_numbers_at_once(self):
        self.assertEqual(after(WATCH, "Releases waiting at Gate B"), [["Run numbers only"]])
        code = nodes(WATCH)["Run numbers only"]["parameters"]["jsCode"]
        self.assertIn(".map(run => run.id)", code)
        self.assertNotIn("display_title", code)
        self.assertNotIn("head_commit", code)

    def test_graphql_asks_for_numbers_states_and_labels_only(self):
        for workflow, name in ((WATCH, "Issues waiting at Gate A"), (DECIDE, "Issue labels")):
            body = nodes(workflow)[name]["parameters"]["jsonBody"]
            for field in ("title", "body", "comments", "author"):
                self.assertNotRegex(body, rf"\b{field}\b", (name, field))

    def test_successful_watch_runs_are_not_saved(self):
        self.assertEqual(WATCH["settings"]["saveDataSuccessExecution"], "none")


class DecideTests(unittest.TestCase):
    CODE = nodes(DECIDE)["Decide"]["parameters"]["jsCode"]

    def test_the_only_write_comes_after_the_checks(self):
        self.assertEqual(after(DECIDE, "Anything to do?"), [["Act on GitHub"], ["Answer page"]])
        self.assertTrue({"Read the switch", "Pending deployments", "Issue labels", "Decide", "Anything to do?"}
                        <= upstream(DECIDE, "Act on GitHub"))
        writers = [node["name"] for node in DECIDE["nodes"]
                   if node["type"].endswith("httpRequest") and node["parameters"].get("method", "GET") != "GET"
                   and node["name"] != "Issue labels"]  # Issue labels is a GraphQL read sent as POST
        self.assertEqual(writers, ["Act on GitHub"])

    def test_gate_b_only_for_the_external_testers_environment(self):
        self.assertIn("item.environment.name === 'testflight-external'", self.CODE)
        self.assertIn("current_user_can_approve", self.CODE)
        self.assertIn("/pending_deployments", self.CODE)

    def test_gate_a_only_for_an_open_issue_waiting_for_approval(self):
        self.assertIn("issue.state !== 'OPEN'", self.CODE)
        self.assertIn("!labels.includes('ready-for-gate')", self.CODE)
        self.assertIn("labels.includes('agent:go')", self.CODE)
        self.assertIn("labels: ['agent:go']", self.CODE)

    def test_a_refusal_keeps_github_s_answer_whole(self):
        code = nodes(DECIDE)["What happened"]["parameters"]["jsCode"]
        self.assertIn("JSON.stringify(r.body)", code)
        self.assertNotRegex(code, r"slice|substring|substr")


if __name__ == "__main__":
    unittest.main()
