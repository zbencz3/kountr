import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";

import { AGENT_JOBS, AGENT_WORKFLOW, RELEASE_JOBS, agentStates, combine, countLabelled, deriveLive, latestRun, openCounts, releaseStates, stateOf } from "../state.js";

const run = (name, status, conclusion, started, extra = {}) => ({
  name,
  status,
  conclusion,
  run_started_at: started,
  html_url: `https://example.test/${name}/${started}`,
  ...extra,
});
const job = (name, status, conclusion = null, steps = [{}]) => ({ name, status, conclusion, steps });

test("a run or job is reduced to one state", () => {
  assert.equal(stateOf(null), "idle");
  assert.equal(stateOf({ status: "queued" }), "running");
  assert.equal(stateOf({ status: "in_progress" }), "running");
  assert.equal(stateOf({ status: "waiting" }), "waiting");
  assert.equal(stateOf({ status: "completed", conclusion: "success" }), "passed");
  assert.equal(stateOf({ status: "completed", conclusion: "failure" }), "failed");
  assert.equal(stateOf({ status: "completed", conclusion: "timed_out" }), "failed");
  assert.equal(stateOf({ status: "completed", conclusion: "cancelled" }), "cancelled");
  assert.equal(stateOf({ status: "completed", conclusion: "skipped" }), "skipped");
});

test("the newest run of a workflow is chosen by start time, not list order", () => {
  const runs = [
    run("CI", "completed", "success", "2026-12-01T10:00:00Z"),
    run("Release", "completed", "success", "2026-12-01T12:00:00Z"),
    run("CI", "completed", "failure", "2026-12-01T11:00:00Z"),
  ];
  assert.equal(latestRun(runs, "CI").conclusion, "failure");
  assert.equal(latestRun(runs, "Nightly"), null);
  assert.equal(latestRun(undefined, "CI"), null);
});

test("release runs that did nothing are passed over", () => {
  const runs = [
    run("Release", "completed", "skipped", "2026-12-02T09:00:00Z"),
    run("Release", "completed", "success", "2026-12-01T09:00:00Z"),
  ];
  assert.equal(latestRun(runs, "Release").run_started_at, "2026-12-01T09:00:00Z");
  assert.equal(latestRun([runs[0]], "Release"), null);
});

test("several jobs combine with failure first, then activity, then success", () => {
  assert.equal(combine(["passed", "failed", "running"]), "failed");
  assert.equal(combine(["passed", "running"]), "running");
  assert.equal(combine(["passed", "skipped"]), "passed");
  assert.equal(combine(["skipped", "skipped"]), "skipped");
  assert.equal(combine([]), "idle");
});

test("a release that is waiting at Gate B", () => {
  const states = releaseStates([
    job("Plan the build", "completed", "success"),
    job("Archive, sign and upload", "completed", "success"),
    job("Tag the released commit", "completed", "success"),
    job("Wait for processing and set the tester notes", "completed", "success"),
    job("Offer the build to external testers", "waiting"),
  ]);
  assert.deepEqual(states, { release: "passed", gateB: "waiting", external: "idle" });
});

test("an approved release shows the gate as passed and the external step's own state", () => {
  const approved = releaseStates([
    job("Archive, sign and upload", "completed", "success"),
    job("Offer the build to external testers", "in_progress"),
  ]);
  assert.deepEqual(approved, { release: "passed", gateB: "passed", external: "running" });

  const failedAfterApproval = releaseStates([
    job("Archive, sign and upload", "completed", "success"),
    job("Offer the build to external testers", "completed", "failure", [{ name: "Add the build" }]),
  ]);
  assert.deepEqual(failedAfterApproval, { release: "passed", gateB: "passed", external: "failed" });
});

test("a rejected approval is not shown as a failed external step", () => {
  const states = releaseStates([
    job("Archive, sign and upload", "completed", "success"),
    job("Offer the build to external testers", "completed", "failure", []),
  ]);
  assert.deepEqual(states, { release: "passed", gateB: "rejected", external: "idle" });
});

test("a failed upload stops the release node and leaves the gate untouched", () => {
  const states = releaseStates([
    job("Plan the build", "completed", "success"),
    job("Archive, sign and upload", "completed", "failure"),
    job("Tag the released commit", "completed", "skipped"),
    job("Offer the build to external testers", "completed", "skipped"),
    job("Open an issue when the train stops", "completed", "success"),
  ]);
  assert.deepEqual(states, { release: "failed", gateB: "idle", external: "skipped" });
});

test("pull requests are not counted as issues", () => {
  assert.deepEqual(openCounts([{ id: 1 }, { id: 2, pull_request: {} }, { id: 3 }]), { issues: 2, pulls: 1 });
  assert.deepEqual(openCounts(undefined), { issues: 0, pulls: 0 });
});

test("the canvas gets a state for each node that has a signal", () => {
  const live = deriveLive({
    runs: [run("CI", "in_progress", null, "2026-12-01T10:00:00Z")],
    releaseJobs: [],
    issues: [{ id: 1, pull_request: {} }],
  });
  assert.equal(live.ci.state, "running");
  assert.equal(live.ci.url, "https://example.test/CI/2026-12-01T10:00:00Z");
  assert.equal(live.merge.label, "1 pull request waiting");
  assert.equal(live.merge.short, "1 to review");
  assert.equal(live.intake.label, "no open issues");
  assert.equal(live.release, undefined, "no release run yet means no live state");
});

test("a release run feeds the release, gate and external nodes", () => {
  const live = deriveLive({
    runs: [run("Release", "waiting", null, "2026-12-01T10:00:00Z")],
    releaseJobs: [
      job("Archive, sign and upload", "completed", "success"),
      job("Offer the build to external testers", "waiting"),
    ],
    issues: [],
  });
  assert.equal(live.release.state, "passed");
  assert.equal(live.gateB.label, "waiting for approval");
  assert.equal(live.gateB.short, "needs approval");
  assert.equal(live.external, undefined);
});

test("the job names match the release workflow", () => {
  const workflow = readFileSync(new URL("../../.github/workflows/release.yml", import.meta.url), "utf8");
  for (const name of Object.keys(RELEASE_JOBS)) {
    assert.ok(workflow.includes(`name: ${name}\n`), `release.yml has no job named "${name}"`);
  }
});

test("every node on the canvas is wired and every live state has a short label", async () => {
  const { EDGES, NODES } = await import("../pipeline.js");
  const ids = new Set(NODES.map((node) => node.id));
  assert.equal(ids.size, NODES.length, "node ids are unique");
  for (const [from, to] of EDGES) assert.ok(ids.has(from) && ids.has(to), `edge ${from} -> ${to}`);
  for (const node of new Set(Object.values(RELEASE_JOBS))) assert.ok(ids.has(node));

  for (const status of [["in_progress", null], ["completed", "success"], ["completed", "failure"], ["completed", "cancelled"], ["completed", "neutral"]]) {
    const live = deriveLive({ runs: [run("CI", status[0], status[1], "2026-12-01T10:00:00Z")], releaseJobs: [], issues: [] });
    assert.ok(live.ci.label && live.ci.short, `labels for ${status.join("/")}`);
    assert.ok(ids.has("ci"));
  }
});

const issue = (...labels) => ({ id: Math.random(), labels: labels.map((name) => ({ name })) });

test("issues waiting at Gate A are those triage cleared and the owner has not decided", () => {
  const issues = [
    issue("ready-for-gate"),
    issue("ready-for-gate", "type:copy"),
    issue("ready-for-gate", "agent:go", "agent:queued"),
    issue("needs-info"),
    { ...issue("ready-for-gate"), pull_request: {} },
  ];
  assert.equal(countLabelled(issues, "ready-for-gate", ["agent:go", "agent:queued", "agent:pr-open"]), 2);
  const live = deriveLive({ runs: [], releaseJobs: [], agentJobs: [], issues });
  assert.equal(live.gateA.state, "waiting");
  assert.equal(live.gateA.short, "2 waiting");
  assert.equal(deriveLive({ runs: [], releaseJobs: [], agentJobs: [], issues: [issue("needs-info")] }).gateA, undefined);
});

test("an agent run lights up implement, self-verify and the pull request", () => {
  const jobs = [
    job("Freeze the approved issue", "completed", "success"),
    job("Attempt 1 / Agent edits the code", "in_progress"),
    job("Attempt 1 / Check the agent's changes", "queued"),
    job("Check the patch and open the pull request", "queued"),
  ];
  assert.deepEqual(agentStates(jobs), { implement: "running", verify: "running", pr: "running" });
  const live = deriveLive({ runs: [run(AGENT_WORKFLOW, "in_progress", null, "2026-12-02T08:00:00Z")], releaseJobs: [], agentJobs: jobs, issues: [] });
  assert.equal(live.implement.state, "running");
  assert.equal(live.verify.short, "running");
  assert.equal(live.implement.url, `https://example.test/${AGENT_WORKFLOW}/2026-12-02T08:00:00Z`);
});

test("a failed agent run shows where it stopped and leaves the pull request node quiet", () => {
  const jobs = [
    job("Attempt 1 / Agent edits the code", "completed", "failure"),
    job("Attempt 1 / Check the agent's changes", "completed", "skipped"),
    job("Check the patch and open the pull request", "completed", "skipped"),
  ];
  const live = deriveLive({ runs: [run(AGENT_WORKFLOW, "completed", "failure", "2026-12-02T08:00:00Z")], releaseJobs: [], agentJobs: jobs, issues: [] });
  assert.equal(live.implement.state, "failed");
  assert.equal(live.pr, undefined);
});

test("the edit job and the check job light up different nodes", () => {
  const states = agentStates([
    job("Attempt 1 / Agent edits the code", "completed", "success"),
    job("Attempt 1 / Check the agent's changes", "in_progress"),
  ]);
  assert.deepEqual(states, { implement: "passed", verify: "running" });
});

test("the plan job lights up the plan node", () => {
  assert.deepEqual(agentStates([job("Plan the change", "in_progress")]), { plan: "running" });
  assert.deepEqual(agentStates([job("Plan the change", "completed", "skipped"), job("Attempt 1 / Agent edits the code", "queued")]), { plan: "skipped", implement: "running" });
});

test("a second attempt replaces the first, unless it never ran", () => {
  const retried = agentStates([
    job("Attempt 1 / Agent edits the code", "completed", "success"),
    job("Attempt 1 / Check the agent's changes", "completed", "failure"),
    job("Attempt 2 / Agent edits the code", "completed", "success"),
    job("Attempt 2 / Check the agent's changes", "completed", "success"),
  ]);
  assert.deepEqual(retried, { implement: "passed", verify: "passed" });
  const notRetried = agentStates([
    job("Attempt 1 / Check the agent's changes", "completed", "success"),
    job("Attempt 2 / Check the agent's changes", "completed", "skipped"),
  ]);
  assert.deepEqual(notRetried, { verify: "passed" });
});

test("the latest triage run feeds the triage node", () => {
  const live = deriveLive({ runs: [run("Triage", "completed", "success", "2026-12-02T08:00:00Z")], releaseJobs: [], agentJobs: [], issues: [] });
  assert.equal(live.triage.state, "passed");
});

test("the agent and triage names match their workflows", () => {
  const gate = readFileSync(new URL("../../.github/workflows/gate-a.yml", import.meta.url), "utf8");
  const attempt = readFileSync(new URL("../../.github/workflows/agent-attempt.yml", import.meta.url), "utf8");
  assert.ok(gate.startsWith(`name: ${AGENT_WORKFLOW}\n`));
  for (const name of Object.keys(AGENT_JOBS)) {
    assert.ok((gate + attempt).includes(`name: ${name}\n`), `no agent job is named "${name}"`);
  }
  assert.ok(gate.includes("name: Attempt 1\n") && gate.includes("name: Attempt 2\n"));
  const triage = readFileSync(new URL("../../.github/workflows/triage.yml", import.meta.url), "utf8");
  assert.ok(triage.startsWith("name: Triage\n"));
});

test("a step the release skipped keeps its build state instead of saying skipped", () => {
  const live = deriveLive({
    runs: [run("Release", "completed", "success", "2026-12-01T10:00:00Z")],
    releaseJobs: [job("Archive, sign and upload", "completed", "success"), job("Offer the build to external testers", "completed", "skipped")],
    agentJobs: [],
    issues: [],
  });
  assert.equal(live.release.state, "passed");
  assert.equal(live.external, undefined);
});
