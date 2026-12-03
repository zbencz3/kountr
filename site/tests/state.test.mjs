import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";

import { NODES as PIPELINE_NODES } from "../pipeline.js";

import { AGENT_JOBS, AGENT_WORKFLOW, agentRunToShow, agentStates, canvasFor, combine, countLabelled, deriveCanvas, deriveLive, findFocus, FLOW, followIssue, FREEZE_JOB, inFlight, lastAgentRun, latestRun, nextStep, openCounts, OWNER_STEPS, RELEASE_JOBS, RELEASE_START, releaseOffer, releaseRow, releaseStates, stateOf, TURN_JOB, withReleaseOffer } from "../state.js";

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
  assert.ok(gate.includes(`name: ${FREEZE_JOB}\n`));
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

test("an approval that was recorded shows on Gate A, and a waiting issue outranks it", () => {
  const runs = [run(AGENT_WORKFLOW, "in_progress", null, "2026-12-02T08:50:00Z")];
  const jobs = [job("Freeze the approved issue", "completed", "success"), job("Plan the change", "completed", "skipped"),
                job("Attempt 1 / Agent edits the code", "completed", "success"), job("Attempt 1 / Check the agent's changes", "queued")];
  const live = deriveLive({ runs, releaseJobs: [], agentJobs: jobs, issues: [issue("ready-for-gate", "agent:go")] });
  assert.equal(live.gateA.short, "approved");
  assert.equal(live.gateA.state, "passed");
  assert.equal(live.plan.short, "skipped: small issue");
  assert.equal(live.implement.state, "passed");
  assert.equal(live.verify.state, "running");

  const waiting = deriveLive({ runs, releaseJobs: [], agentJobs: jobs, issues: [issue("ready-for-gate")] });
  assert.equal(waiting.gateA.state, "waiting");
  assert.equal(waiting.gateA.short, "1 waiting");
});

test("a run in which the owner check stopped a stranger's label does not look like an approval", () => {
  const live = deriveLive({ runs: [run(AGENT_WORKFLOW, "completed", "success", "2026-12-02T08:50:00Z")], releaseJobs: [],
    agentJobs: [job("Freeze the approved issue", "completed", "skipped")], issues: [] });
  assert.equal(live.gateA, undefined);
});

// ------------------------------------------------------------------ following one issue

const numbered = (number, title, ...labels) => ({ number, title, html_url: `https://example.test/issues/${number}`, labels: labels.map((name) => ({ name })) });
const agentRun = (status, conclusion = null, title = "Issue #17") => run(AGENT_WORKFLOW, status, conclusion, "2026-12-02T08:50:00Z", { display_title: title });
const checking = [job("Freeze the approved issue", "completed", "success"), job("Plan the change", "completed", "skipped"),
  job("Attempt 1 / Agent edits the code", "completed", "success"), job("Attempt 1 / Check the agent's changes", "queued")];

test("an agent run in flight puts the issue at the first step that has not finished", () => {
  const focus = findFocus({ runs: [agentRun("in_progress")], agentJobs: checking, issues: [numbered(17, "Friendlier empty state", "agent:queued")] });
  assert.deepEqual(focus, { issue: 17, title: "Friendlier empty state", node: "verify", state: "running", detail: "waiting for a runner",
    url: `https://example.test/${AGENT_WORKFLOW}/2026-12-02T08:50:00Z` });
  const started = [...checking.slice(0, 3), job("Attempt 1 / Check the agent's changes", "in_progress")];
  assert.equal(findFocus({ runs: [agentRun("in_progress")], agentJobs: started, issues: [] }).detail, "running now");
});

test("a second attempt puts the issue back at the edit step", () => {
  const retry = [...checking.slice(0, 3), job("Attempt 1 / Check the agent's changes", "completed", "failure"), job("Attempt 2 / Agent edits the code", "in_progress")];
  assert.equal(findFocus({ runs: [agentRun("in_progress")], agentJobs: retry, issues: [] }).node, "implement");
});

test("a run with no issue number in its title falls back to the approved issue", () => {
  const focus = findFocus({ runs: [agentRun("in_progress", null, "Gate A and agent run")], agentJobs: checking, issues: [numbered(17, "Friendlier empty state", "agent:queued")] });
  assert.equal(focus.issue, 17);
  const approved = findFocus({ runs: [agentRun("in_progress", null, "Gate A and agent run")], agentJobs: checking, issues: [numbered(17, "Friendlier empty state", "agent:go")] });
  assert.equal(approved.issue, 17);
});

test("with a pull request open the issue is at CI, then at the owner's merge", () => {
  const issues = [numbered(17, "Friendlier empty state", "agent:pr-open")];
  const ci = (status, conclusion) => run("CI", status, conclusion, "2026-12-02T09:10:00Z", { head_branch: "agent/issue-17" });
  const done = agentRun("completed", "success");
  assert.equal(findFocus({ runs: [done, ci("in_progress", null)], agentJobs: [], issues }).node, "ci");
  const failed = findFocus({ runs: [done, ci("completed", "failure")], agentJobs: [], issues });
  assert.deepEqual([failed.node, failed.state], ["ci", "failed"]);
  const merge = findFocus({ runs: [done, ci("completed", "success")], agentJobs: [], issues });
  assert.deepEqual([merge.node, merge.state, merge.issue], ["merge", "waiting", 17]);
  // CI on somebody else's branch says nothing about this issue.
  const other = run("CI", "in_progress", null, "2026-12-02T09:20:00Z", { head_branch: "docs/operating" });
  assert.equal(findFocus({ runs: [done, other], agentJobs: [], issues }).node, "merge");
});

test("an issue triage cleared waits at Gate A; nothing in flight means no focus", () => {
  const focus = findFocus({ runs: [], agentJobs: [], issues: [numbered(21, "Later", "ready-for-gate"), numbered(19, "Sooner", "ready-for-gate")] });
  assert.deepEqual([focus.issue, focus.node, focus.state], [19, "gateA", "waiting"]);
  assert.equal(findFocus({ runs: [agentRun("completed", "failure")], agentJobs: [], issues: [numbered(17, "x", "needs-human")] }), null);
  assert.equal(findFocus({ runs: [], agentJobs: [], issues: [{ ...numbered(22, "a pull request", "ready-for-gate"), pull_request: {} }] }), null);
});

test("the canvas follows the issue: done behind it, one current step, up next ahead", () => {
  const older = run("CI", "completed", "success", "2026-12-01T20:00:00Z", { head_branch: "docs/operating" });
  const { live, focus } = deriveCanvas({ runs: [agentRun("in_progress"), older, run("Triage", "completed", "success", "2026-12-02T08:00:00Z")],
    releaseJobs: [], agentJobs: checking, issues: [numbered(17, "Friendlier empty state", "agent:queued", "ready-for-gate", "agent:go")] });
  assert.equal(focus.node, "verify");
  assert.deepEqual([live.triage.state, live.gateA.short, live.plan.short, live.implement.state], ["passed", "approved", "skipped: small issue", "passed"]);
  assert.deepEqual([live.verify.current, live.verify.state, live.verify.short], [true, "running", "waiting for a runner"]);
  // The pull request and CI have not happened for this issue, whatever an older pull request's CI said.
  assert.deepEqual([live.pr.short, live.ci.short, live.ci.state, live.release.short], ["up next", "up next", "idle", "up next"]);
  assert.equal(Object.values(live).filter((node) => node.current).length, 1);
  assert.equal(live.intake.short, "1 open");
});

test("something else waiting for the owner stays visible while an issue is followed", () => {
  const issues = [numbered(17, "In flight", "agent:queued"), numbered(18, "Waiting", "ready-for-gate"), { ...numbered(16, "A pull request"), pull_request: {} }];
  const { live } = deriveCanvas({ runs: [agentRun("in_progress")], releaseJobs: [], agentJobs: checking, issues });
  assert.deepEqual([live.gateA.state, live.gateA.short], ["waiting", "1 waiting"]);
  assert.equal(live.merge.state, "waiting");
});

test("with nothing in flight the canvas is each node's own last state", () => {
  const data = { runs: [run("CI", "completed", "success", "2026-12-01T20:00:00Z")], releaseJobs: [], agentJobs: [], issues: [] };
  assert.deepEqual(deriveCanvas(data), { live: deriveLive(data), focus: null });
  assert.equal(followIssue({ ci: 1 }, null).ci, 1);
});

test("the flow names every node once and the agent run names itself after the issue number only", async () => {
  const { NODES } = await import("../pipeline.js");
  assert.deepEqual([...FLOW].sort(), NODES.map((node) => node.id).sort());
  const gate = readFileSync(new URL("../../.github/workflows/gate-a.yml", import.meta.url), "utf8");
  assert.ok(gate.includes('\nrun-name: "Issue #${{ github.event.issue.number || inputs.issue }}"\n'));
});

test("an agent run is found by its workflow file, because run-name replaces the run's name", () => {
  // The shape GitHub returned for the first run after run-name was added.
  const named = { name: "Issue #17", display_title: "Issue #17", path: ".github/workflows/gate-a.yml", status: "in_progress", conclusion: null,
    run_started_at: "2026-12-02T09:40:00Z", html_url: "https://example.test/run" };
  assert.equal(latestRun([named], AGENT_WORKFLOW), named);
  assert.equal(latestRun([named], "CI"), null);
  const { live, focus } = deriveCanvas({ runs: [named], releaseJobs: [], agentJobs: checking, issues: [] });
  assert.deepEqual([focus.issue, focus.node, live.verify.current], [17, "verify", true]);
});

test("the text inside a node fits the node, while the line above the canvas says it in full", async () => {
  // "waiting for the owner's review" ran out of the Human merge node and over its neighbour.
  const { NODES } = await import("../pipeline.js");
  const fits = (data) => {
    const { live, focus } = deriveCanvas({ releaseJobs: [], agentJobs: [], runs: [], ...data });
    const kind = NODES.find((node) => node.id === focus.node).kind;
    assert.ok(live[focus.node].short.length <= (kind === "gate" ? 18 : 22), `"${live[focus.node].short}" is too long for a ${kind}`);
    return [live[focus.node].short, focus.detail];
  };
  assert.deepEqual(fits({ issues: [numbered(17, "x", "agent:pr-open")] }), ["needs your review", "waiting for the owner's review"]);
  assert.deepEqual(fits({ issues: [numbered(19, "x", "ready-for-gate")] }), ["needs approval", "waiting for the owner's approval"]);
  const ci = (status, conclusion) => run("CI", status, conclusion, "2026-12-02T09:10:00Z", { head_branch: "agent/issue-17" });
  fits({ runs: [ci("in_progress", null)], issues: [numbered(17, "x", "agent:pr-open")] });
  fits({ runs: [ci("completed", "failure")], issues: [numbered(17, "x", "agent:pr-open")] });
  fits({ runs: [agentRun("in_progress")], agentJobs: checking, issues: [] });
  fits({ runs: [agentRun("in_progress")], agentJobs: [job("Freeze the approved issue", "completed", "success")], issues: [] });
});

test("while an issue is followed every step is done, current or not reached", () => {
  const { live } = deriveCanvas({ runs: [agentRun("in_progress"), run("Triage", "completed", "success", "2026-12-02T08:00:00Z")], releaseJobs: [],
    agentJobs: checking, issues: [numbered(17, "Friendlier empty state", "agent:queued")] });
  const mark = (node) => ["behind", "current", "ahead"].filter((name) => live[node]?.[name]).join();
  assert.deepEqual(FLOW.map(mark), ["behind", "behind", "behind", "behind", "behind", "current", "ahead", "ahead", "ahead", "ahead", "ahead", "ahead", "ahead"]);
  // Intake is done for this issue and still counts what is open; the plan was skipped, so it gets no tick.
  assert.deepEqual([live.intake.state, live.intake.short], ["passed", "1 open"]);
  assert.equal(live.plan.state, "idle");
  // Steps after the release keep their own words.
  assert.equal(live.gateB.short, undefined);
});

test("a step after the release that is busy with an earlier release keeps its state", () => {
  const releasing = [run("Release", "waiting", null, "2026-12-02T07:00:00Z"), agentRun("in_progress")];
  const jobs = [job("Archive, sign and upload", "completed", "success"), job("Offer the build to external testers", "waiting")];
  const { live } = deriveCanvas({ runs: releasing, releaseJobs: jobs, agentJobs: checking, issues: [] });
  assert.equal(live.gateB.state, "waiting");
  assert.equal(live.gateB.ahead, undefined);
});

test("the newest finished agent run is offered for the idle line, and a run still going is not", () => {
  const finished = { ...agentRun("completed", "failure"), run_started_at: "2026-12-02T08:00:00Z" };
  const going = { ...agentRun("in_progress", null, "Issue #18"), run_started_at: "2026-12-02T09:00:00Z" };
  assert.deepEqual(lastAgentRun([going, finished, run("CI", "completed", "success", "2026-12-02T10:00:00Z")]),
    { issue: 17, state: "failed", url: finished.html_url, at: "2026-12-02T08:00:00Z" });
  assert.equal(lastAgentRun([going]), null);
  assert.equal(lastAgentRun([]), null);
});

// ------------------------------------------------------------------ several issues at once

const queuedAt = (number, title, time) => ({ ...numbered(number, title, "agent:queued"), queued_at: time });

test("every issue in the pipeline gets a row, oldest issue first", () => {
  const ci = run("CI", "in_progress", null, "2026-12-02T09:10:00Z", { head_branch: "agent/issue-14" });
  const issues = [
    numbered(21, "Waits for approval", "ready-for-gate"),
    queuedAt(19, "Second in the queue", "2026-12-02T08:55:00Z"),
    queuedAt(17, "Being worked on", "2026-12-02T08:40:00Z"),
    numbered(14, "Has a pull request", "agent:pr-open"),
    queuedAt(18, "Third in the queue", "2026-12-02T08:58:00Z"),
    numbered(30, "Needs more detail", "needs-info"),
    { ...numbered(22, "A pull request", "agent:queued"), pull_request: {} },
  ];
  const rows = inFlight({ runs: [agentRun("in_progress"), ci], agentJobs: checking, issues });
  assert.deepEqual(rows.map((row) => [row.issue, row.node, row.state, row.short ?? row.detail]), [
    [14, "ci", "running", "checks running"],
    [17, "verify", "running", "waiting for a runner"],
    [18, "plan", "waiting", "queued, 2 ahead"],
    [19, "plan", "waiting", "queued, 1 ahead"],
    [21, "gateA", "waiting", "needs approval"],
  ]);
  assert.equal(rows[2].title, "Third in the queue");
  assert.equal(rows[2].url, "https://example.test/issues/18");
  assert.equal(rows[2].detail, "approved; queued for the agent, 2 ahead of it");
});

test("the queue is read in the order of approval, not of issue number", () => {
  const issues = [queuedAt(5, "Approved last", "2026-12-02T12:00:00Z"), queuedAt(20, "Approved first", "2026-12-02T10:00:00Z")];
  const waiting = inFlight({ runs: [], agentJobs: [], issues });
  assert.deepEqual(waiting.map((row) => [row.issue, row.short]), [[5, "queued, 1 ahead"], [20, "next in the queue"]]);
  // Without the time, the lower number is taken to be first.
  const untimed = inFlight({ runs: [], agentJobs: [], issues: [numbered(8, "b", "agent:queued"), numbered(7, "a", "agent:queued")] });
  assert.deepEqual(untimed.map((row) => row.short), ["next in the queue", "queued, 1 ahead"]);
});

test("with nothing in the pipeline there are no rows, and one issue gives one row equal to the focus", () => {
  assert.deepEqual(inFlight({ runs: [], agentJobs: [], issues: [numbered(30, "x", "needs-info")] }), []);
  assert.deepEqual(inFlight({ runs: [], agentJobs: [], issues: [] }), []);
  const data = { runs: [agentRun("in_progress")], agentJobs: checking, issues: [numbered(17, "Friendlier empty state", "agent:queued")] };
  assert.deepEqual(inFlight(data), [findFocus(data)]);
});

test("the canvas follows the issue the reader picked, and there is none once it has left", () => {
  const data = { runs: [agentRun("in_progress")], releaseJobs: [], agentJobs: checking,
    issues: [queuedAt(17, "Being worked on", "2026-12-02T08:40:00Z"), queuedAt(19, "Queued", "2026-12-02T08:55:00Z"), numbered(21, "At the gate", "ready-for-gate")] };
  assert.equal(deriveCanvas(data).focus.issue, 17);
  const picked = canvasFor(data, 19);
  assert.deepEqual([picked.focus.issue, picked.focus.node, picked.live.plan.current, picked.live.plan.short], [19, "plan", true, "queued, 1 ahead"]);
  // Another issue waits for the owner at Gate A, and the gate keeps saying so.
  assert.equal(picked.live.gateA.state, "waiting");
  assert.equal(canvasFor({ ...data, issues: data.issues.slice(0, 2) }, 19).live.gateA.behind, true);
  // Nothing after the gate is shown as done for an issue the agent has not started.
  assert.deepEqual([picked.live.implement.ahead, picked.live.verify.ahead], [true, true]);
  assert.equal(canvasFor(data, 21).focus.node, "gateA");
  assert.deepEqual(canvasFor(data, 17), deriveCanvas(data));
  assert.equal(canvasFor(data, 99), null);
});

test("the run doing the work is shown, not a later run that only found it must wait", () => {
  const working = { ...agentRun("in_progress"), run_started_at: "2026-12-02T09:00:00Z" };
  const waiting = { ...agentRun("in_progress", null, "Issue #18"), run_started_at: "2026-12-02T09:10:00Z" };
  const steppedAside = { ...agentRun("completed", "success", "Issue #18"), run_started_at: "2026-12-02T09:10:00Z" };
  assert.equal(agentRunToShow([waiting, working]), working);
  assert.equal(agentRunToShow([steppedAside, working]), working);
  assert.equal(agentRunToShow([steppedAside]), steppedAside);
  assert.equal(findFocus({ runs: [steppedAside, working], agentJobs: checking, issues: [] }).issue, 17);
});

test("the turn job counts as Gate A and is named as in the workflow", () => {
  const jobs = [job("Freeze the approved issue", "completed", "success"), job(TURN_JOB, "in_progress")];
  assert.equal(findFocus({ runs: [agentRun("in_progress")], agentJobs: jobs, issues: [] }).node, "gateA");
  const gate = readFileSync(new URL("../../.github/workflows/gate-a.yml", import.meta.url), "utf8");
  assert.ok(gate.includes(`name: ${TURN_JOB}\n`));
});

test("a queued issue's text fits a node", async () => {
  const many = Array.from({ length: 12 }, (_, index) => queuedAt(40 + index, "x", `2026-12-02T10:${String(index).padStart(2, "0")}:00Z`));
  for (const row of inFlight({ runs: [], agentJobs: [], issues: many })) assert.ok(row.short.length <= 22, row.short);
});

test("a release is offered when main has app changes the newest build lacks, and none is under way", () => {
  const ahead = { tag: "v1.0-build26120101", commits: 5, app_changed: true };
  assert.deepEqual(releaseOffer({ unreleased: ahead, runs: [] }), { tag: "v1.0-build26120101", build: "26120101" });
  assert.equal(releaseOffer({ unreleased: { ...ahead, app_changed: false }, runs: [] }), null);
  assert.equal(releaseOffer({ unreleased: { ...ahead, commits: 0 }, runs: [] }), null);
  assert.equal(releaseOffer({ unreleased: null, runs: [] }), null);
  assert.equal(releaseOffer({ runs: [] }), null);
  // Not while a release is running or waiting at Gate B; again after it finished.
  assert.equal(releaseOffer({ unreleased: ahead, runs: [run("Release", "in_progress", null, "2026-12-02T10:00:00Z")] }), null);
  assert.equal(releaseOffer({ unreleased: ahead, runs: [run("Release", "waiting", null, "2026-12-02T10:00:00Z")] }), null);
  assert.notEqual(releaseOffer({ unreleased: ahead, runs: [run("Release", "completed", "success", "2026-12-02T10:00:00Z")] }), null);
});

test("the offer shows on the release step, except while that step is part of an issue's story", async () => {
  const offer = { tag: "v1.0-build26120101", build: "26120101" };
  const idle = withReleaseOffer({ release: { state: "passed", short: "passed" } }, offer);
  assert.deepEqual([idle.release.state, idle.release.short, idle.release.url], ["waiting", "ready to release", RELEASE_START]);
  const ahead = { release: { state: "idle", short: "up next", ahead: true } };
  assert.equal(withReleaseOffer(ahead, offer), ahead);
  const none = { release: { state: "passed", short: "passed" } };
  assert.equal(withReleaseOffer(none, null), none);
  const { NODES } = await import("../pipeline.js");
  assert.ok(idle.release.short.length <= 22);
  assert.ok(NODES.find((node) => node.id === "release").links.some((link) => link.href === RELEASE_START));
  assert.ok(readFileSync(new URL("../../.github/workflows/release.yml", import.meta.url), "utf8").includes("workflow_dispatch:"));
});

test("the merge step leads to the pull request itself", async () => {
  // "Tapping Human merge should take me to the PR": it led to the issue, or to the list.
  const issues = [numbered(35, "Widget name", "agent:pr-open")];
  const pulls = [{ number: 39, html_url: "https://example.test/pull/39", head: "agent/issue-35" }, { number: 40, html_url: "https://example.test/pull/40", head: "docs/other" }];
  const done = agentRun("completed", "success", "Issue #35");
  const ci = run("CI", "completed", "success", "2026-12-02T09:10:00Z", { head_branch: "agent/issue-35" });
  const { live, focus } = deriveCanvas({ runs: [done, ci], releaseJobs: [], agentJobs: [], issues, pulls });
  assert.deepEqual([focus.node, focus.url, live.merge.url], ["merge", "https://example.test/pull/39", "https://example.test/pull/39"]);
  assert.equal(inFlight({ runs: [done, ci], agentJobs: [], issues, pulls })[0].url, "https://example.test/pull/39");
  // A status file without the list (an older one) still gives a link.
  assert.equal(findFocus({ runs: [done, ci], agentJobs: [], issues }).url, ci.html_url);

  // Nothing followed: one open pull request is linked directly, several lead to the list.
  const one = [{ ...numbered(41, "A pull request"), pull_request: {} }];
  assert.equal(deriveLive({ runs: [], releaseJobs: [], agentJobs: [], issues: one }).merge.url, "https://example.test/issues/41");
  const two = [...one, { ...numbered(42, "Another"), pull_request: {} }];
  assert.equal(deriveLive({ runs: [], releaseJobs: [], agentJobs: [], issues: two }).merge.url, "https://github.com/zbencz3/kountr/pulls");

  const { NODES } = await import("../pipeline.js");
  assert.deepEqual(OWNER_STEPS.filter((id) => id !== "release").sort(), NODES.filter((node) => node.kind === "gate").map((node) => node.id).sort());
});

test("a release under way stays visible while an issue is followed", () => {
  // The owner started a release while issue 36 was being checked: the Release step said "up next".
  const releasing = run("Release", "in_progress", null, "2026-12-02T14:40:39Z");
  const jobs = [job("Plan the build", "completed", "success"), job("Archive, sign and upload", "in_progress")];
  const data = { runs: [releasing, agentRun("in_progress", null, "Issue #36")], releaseJobs: jobs, agentJobs: checking, issues: [numbered(36, "Haptics", "agent:queued")] };
  const { live, focus } = deriveCanvas(data);
  assert.deepEqual([focus.issue, focus.node], [36, "verify"]);
  assert.deepEqual([live.release.state, live.release.ahead, live.release.url], ["running", undefined, releasing.html_url]);
  assert.equal(live.pr.short, "up next");
  assert.deepEqual(releaseRow(data), { issue: null, title: "Release to TestFlight", url: releasing.html_url, node: "release", state: "running", detail: "building, signing and uploading" });
});

test("the release row follows the release to Gate B and beyond, and goes when it is over", () => {
  const built = ["Plan the build", "Archive, sign and upload", "Tag the released commit", "Wait for processing and set the tester notes"].map((name) => job(name, "completed", "success"));
  const waiting = releaseRow({ runs: [run("Release", "waiting", null, "2026-12-02T14:40:39Z")], releaseJobs: [...built, job("Offer the build to external testers", "waiting")] });
  assert.deepEqual([waiting.node, waiting.state, waiting.short], ["gateB", "waiting", "needs approval"]);
  const offering = releaseRow({ runs: [run("Release", "in_progress", null, "2026-12-02T14:40:39Z")], releaseJobs: [...built, job("Offer the build to external testers", "in_progress")] });
  assert.deepEqual([offering.node, offering.state], ["external", "running"]);
  assert.equal(releaseRow({ runs: [run("Release", "completed", "success", "2026-12-02T14:40:39Z")], releaseJobs: built }), null);
  assert.equal(releaseRow({ runs: [run("Release", "completed", "skipped", "2026-12-02T14:50:00Z")], releaseJobs: [] }), null);
  assert.equal(releaseRow({ runs: [], releaseJobs: [] }), null);
});

test("a change that is being made again shows as queued, not as waiting for review", () => {
  // Main overtook issue 37's pull request; the issue went back into the queue with its pull request still open.
  const issues = [numbered(37, "Chart text", "agent:pr-open", "agent:queued")];
  const rows = inFlight({ runs: [], agentJobs: [], issues });
  assert.deepEqual([rows.length, rows[0].node, rows[0].short], [1, "plan", "next in the queue"]);
  assert.equal(findFocus({ runs: [], agentJobs: [], issues }), null);
  // Once the new run has finished and the label is off, it is a pull request to review again.
  assert.equal(findFocus({ runs: [], agentJobs: [], issues: [numbered(37, "Chart text", "agent:pr-open")] }).node, "merge");
});

test("a revision after the owner's review waits in the queue and says so", () => {
  const issues = [numbered(36, "Haptics", "agent:pr-open", "agent:queued", "agent:revise")];
  const [row] = inFlight({ runs: [], agentJobs: [], issues });
  assert.deepEqual([row.node, row.short, row.detail], ["plan", "next in the queue", "revision after your review; next in the queue for the agent"]);
  const [plain] = inFlight({ runs: [], agentJobs: [], issues: [numbered(37, "Text", "agent:queued")] });
  assert.equal(plain.detail, "approved; next in the queue for the agent");
});

test("every step says what to do next, and the owner's steps name the action", () => {
  for (const node of PIPELINE_NODES) assert.ok(typeof node.next === "string" && node.next.length > 20, node.id);
  const next = Object.fromEntries(PIPELINE_NODES.map((node) => [node.id, node.next]));
  assert.match(next.gateA, /agent:go/);
  assert.match(next.gateA, /spec:go/);
  assert.match(next.gateB, /testflight-external/);
  assert.match(next.merge, /Merge it/);
  assert.match(next.merge, /Request changes/);
  assert.match(next.release, /Run workflow on main/);
  for (const id of ["plan", "implement", "verify", "pr", "external"]) assert.match(next[id], /^Nothing to do/, id);
});

test("the next step is the owner's move when one of the owner's steps is where things stand", () => {
  const gateB = PIPELINE_NODES.find((node) => node.id === "gateB");
  const waiting = nextStep(gateB, { state: "waiting", url: "https://example.test/run/1" });
  assert.equal(waiting.title, "Your move now");
  assert.equal(waiting.url, "https://example.test/run/1");
  assert.equal(waiting.linkLabel, "Open it on GitHub");
  const followed = nextStep(PIPELINE_NODES.find((node) => node.id === "merge"), { state: "idle", current: true, url: "https://example.test/pull/9" });
  assert.equal(followed.title, "Your move now");
});

test("a working step says what happens now, and a step nothing is at gives the general instruction", () => {
  const implement = PIPELINE_NODES.find((node) => node.id === "implement");
  assert.equal(nextStep(implement, { state: "running", url: "https://example.test/run/2" }).title, "What happens now");
  for (const current of [undefined, { state: "passed" }, { state: "running", behind: true }, { state: "idle", ahead: true }]) {
    const step = nextStep(implement, current);
    assert.equal(step.title, "When an issue gets here", JSON.stringify(current));
    assert.equal(step.url, null);
  }
  assert.equal(nextStep(PIPELINE_NODES.find((node) => node.id === "gateB"), undefined).title, "When a release gets here");
});

test("an owner's step that is busy says to wait, not to act", () => {
  for (const id of ["release", "gateA"]) {
    const step = nextStep(PIPELINE_NODES.find((node) => node.id === id), { state: "running", url: "https://example.test/run/3" });
    assert.equal(step.title, "What happens now", id);
    assert.match(step.text, /Nothing to do until it finishes/, id);
    assert.doesNotMatch(step.text, /Run workflow|add the agent:go/, id);
    assert.equal(step.linkLabel, "Follow it on GitHub");
  }
});

test("a failed step needs the owner, whichever step it is", () => {
  const step = nextStep(PIPELINE_NODES.find((node) => node.id === "implement"), { state: "failed", current: true, url: "https://example.test/run/4" });
  assert.equal(step.title, "Needs you");
  assert.equal(step.yours, true);
  assert.equal(step.url, "https://example.test/run/4");
  assert.doesNotMatch(step.text, /^Nothing to do/);
});
