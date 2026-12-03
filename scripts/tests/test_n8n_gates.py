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
ERRORS = load("kountr-gates-errors.json")
BOTH = (WATCH, DECIDE)
ALL = (WATCH, DECIDE, ERRORS)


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
    def test_no_ai_or_agent_node_runs_in_any_workflow(self):
        for workflow in ALL:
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
        for workflow in ALL:
            text = json.dumps(workflow)
            expected = {WATCH["id"]: {"BZAP_URL", "GATE_CODE"}, DECIDE["id"]: {"GATE_CODE"}, ERRORS["id"]: {"BZAP_URL"}}[workflow["id"]]
            self.assertEqual(set(re.findall(r"\$env\.([A-Z_]+)", text)), expected, workflow["name"])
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

    def test_watch_runs_are_not_saved_whether_they_succeed_or_fail(self):
        # A saved failed run would keep the raw list of waiting runs, commit text included.
        self.assertEqual(WATCH["settings"]["saveDataSuccessExecution"], "none")
        self.assertEqual(WATCH["settings"]["saveDataErrorExecution"], "none")

    def test_a_github_reply_without_data_fails_instead_of_reading_as_nothing_waiting(self):
        code = nodes(WATCH)["New since last look"]["parameters"]["jsCode"]
        self.assertIn("if (!answer.data || !answer.data.repository || !answer.data.repository.issues) {", code)
        self.assertLess(code.index("throw new Error"), code.index("memory.seen = "))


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

    def test_the_code_from_the_push_is_checked_before_anything_else(self):
        fields = {field["fieldLabel"]: field for field in nodes(DECIDE)["Kountr gates form"]["parameters"]["formFields"]["values"]}
        self.assertEqual(fields["Code"]["fieldType"], "password")
        self.assertTrue(fields["Code"]["requiredField"])
        self.assertIn("const expected = String($env.GATE_CODE || '');", self.CODE)
        self.assertIn("let same = expected.length > 0 && given.length === expected.length;", self.CODE)
        wrong = self.CODE.index("return stop('Wrong code'")
        self.assertLess(wrong, self.CODE.index("sw.statusCode === 200"))
        self.assertLess(wrong, self.CODE.index("act: true"))
        watch = nodes(WATCH)["New since last look"]["parameters"]["jsCode"]
        self.assertEqual(watch.count("code ${$env.GATE_CODE}"), 2)  # the code travels in both pushes

    def test_every_url_decide_builds_is_on_this_repository(self):
        urls = re.findall(r"url: `([^`]*)`", self.CODE)
        self.assertEqual(len(urls), 3)
        for url in urls:
            self.assertTrue(url.startswith("${repo}/"), url)
        self.assertIn("const repo = 'https://api.github.com/repos/zbencz3/kountr';", self.CODE)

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


class ErrorWorkflowTests(unittest.TestCase):
    CODE = nodes(ERRORS)["What failed, once an hour"]["parameters"]["jsCode"]

    def test_both_gate_workflows_report_their_failures_to_it(self):
        for workflow in BOTH:
            self.assertEqual(workflow["settings"]["errorWorkflow"], ERRORS["id"])
        self.assertEqual(nodes(ERRORS)["A gate workflow failed"]["type"], "n8n-nodes-base.errorTrigger")

    def test_it_holds_no_credential_and_its_only_output_is_the_push(self):
        for node in ERRORS["nodes"]:
            self.assertNotIn("credentials", node, node["name"])
        self.assertEqual(after(ERRORS, "A gate workflow failed"), [["What failed, once an hour"]])
        self.assertEqual(after(ERRORS, "What failed, once an hour"), [["Push to the owner's phone"]])
        self.assertEqual(nodes(ERRORS)["Push to the owner's phone"]["parameters"]["url"], "={{ $env.BZAP_URL }}")

    def test_one_push_an_hour_per_failure_and_the_message_is_whole(self):
        self.assertIn("const HOUR = 60 * 60 * 1000;", self.CODE)
        self.assertIn("if (seen && now - seen.at < HOUR) { seen.held = (seen.held || 0) + 1; return []; }", self.CODE)
        self.assertIn("more time(s) in the last hour without a push", self.CODE)
        self.assertIn("const signature = `${workflow} | ${node} | ${message}`;", self.CODE)
        self.assertNotRegex(self.CODE, r"slice|substring|substr")  # n8n's message is never cut


if __name__ == "__main__":
    unittest.main()
