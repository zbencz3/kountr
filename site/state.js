// Turns what the GitHub API returns into a state for each node on the canvas.
// Pure functions only: no network, no DOM. Tested in site/tests/state.test.mjs.

export const RELEASE_WORKFLOW = "Release";
export const CI_WORKFLOW = "CI";
export const TRIAGE_WORKFLOW = "Triage";
export const AGENT_WORKFLOW = "Gate A and agent run";

// Job names in gate-a.yml and agent-attempt.yml, and the canvas node each one lights up. The jobs of
// an attempt are reported as "Attempt 1 / <name>", so names are matched by their ending.
export const AGENT_JOBS = {
  "Plan the change": "plan",
  "Agent edits the code": "implement",
  "Check the agent's changes": "verify",
  "Check the patch and open the pull request": "pr",
};

// Job names in .github/workflows/release.yml, and the canvas node each one belongs to.
export const RELEASE_JOBS = {
  "Plan the build": "release",
  "Archive, sign and upload": "release",
  "Tag the released commit": "release",
  "Wait for processing and set the tester notes": "release",
  "Offer the build to external testers": "external",
};

const FAILED = new Set(["failure", "timed_out", "startup_failure"]);
const ACTIVE = new Set(["queued", "in_progress", "requested", "pending"]);

/** One run or job, reduced to: idle, running, waiting, passed, failed, cancelled or skipped. */
export function stateOf(item) {
  if (!item) return "idle";
  if (item.status === "waiting") return "waiting";
  if (ACTIVE.has(item.status)) return "running";
  if (item.status !== "completed") return "idle";
  if (item.conclusion === "success") return "passed";
  if (FAILED.has(item.conclusion)) return "failed";
  if (item.conclusion === "cancelled") return "cancelled";
  return "skipped"; // skipped, neutral, stale
}

/**
 * The newest run of a workflow. Runs that did nothing are passed over: every push to main creates a
 * Release run whose jobs are all skipped until releases on merge are switched on.
 */
export function latestRun(runs, workflowName) {
  const ofWorkflow = (runs ?? [])
    .filter((run) => run.name === workflowName)
    .sort((a, b) => new Date(b.run_started_at ?? b.created_at) - new Date(a.run_started_at ?? a.created_at));
  return ofWorkflow.find((run) => run.conclusion !== "skipped") ?? null;
}

/** Several jobs seen as one node: a failure wins, then activity, then success. */
export function combine(states) {
  const seen = new Set(states);
  for (const state of ["failed", "waiting", "running", "cancelled"]) {
    if (seen.has(state)) return state;
  }
  if (seen.has("passed")) return "passed";
  return seen.has("skipped") ? "skipped" : "idle";
}

/** States of the release, Gate B and external nodes from the jobs of one Release run. */
export function releaseStates(jobs) {
  const byNode = { release: [], external: [] };
  for (const job of jobs ?? []) {
    const node = RELEASE_JOBS[job.name];
    if (node) byNode[node].push(job);
  }
  const release = combine(byNode.release.map(stateOf));
  const externalJob = byNode.external[0];
  const external = stateOf(externalJob);

  // The external job waits for the owner's approval before it starts. A job that ended in failure
  // without running a single step was rejected (or its approval expired).
  let gate = "idle";
  if (external === "waiting") gate = "waiting";
  else if (external === "failed" && (externalJob.steps ?? []).length === 0) gate = "rejected";
  else if (["running", "passed", "failed"].includes(external)) gate = "passed";

  return {
    release,
    gateB: gate,
    external: external === "waiting" || gate === "rejected" ? "idle" : external,
  };
}

/** States of the implement, self-verify and pull request nodes from the jobs of one agent run. */
export function agentStates(jobs) {
  const states = {};
  for (const job of jobs ?? []) {
    const name = Object.keys(AGENT_JOBS).find((known) => job.name === known || job.name.endsWith(` / ${known}`));
    const state = stateOf(job);
    // A second attempt replaces the first, unless it never ran.
    if (name && !(state === "skipped" && states[AGENT_JOBS[name]])) states[AGENT_JOBS[name]] = state;
  }
  return states;
}

/** How many open issues carry a label. Pull requests are not issues. */
export function countLabelled(issues, wanted, without = []) {
  return (issues ?? []).filter((item) => {
    if (item.pull_request) return false;
    const names = (item.labels ?? []).map((label) => (typeof label === "string" ? label : label.name));
    return names.includes(wanted) && !without.some((name) => names.includes(name));
  }).length;
}

/** Open issues and open pull requests. The issues endpoint returns pull requests too. */
export function openCounts(issues) {
  const list = issues ?? [];
  const pulls = list.filter((item) => item.pull_request).length;
  return { issues: list.length - pulls, pulls };
}

const plural = (count, word) => `${count} ${word}${count === 1 ? "" : "s"}`;

const RUN_LABEL = {
  running: "running now",
  waiting: "waiting for approval",
  passed: "last run passed",
  failed: "last run failed",
  cancelled: "last run cancelled",
  skipped: "last run skipped",
  rejected: "rejected by the owner",
};
// The same, short enough for a node on the canvas.
const RUN_SHORT = {
  running: "running",
  waiting: "needs approval",
  passed: "passed",
  failed: "failed",
  cancelled: "cancelled",
  skipped: "skipped",
  rejected: "rejected",
};

/**
 * The live state of every node that has one: { nodeId: { state, label, short, url } }.
 * A node that is missing here has no live signal yet and shows only its build state.
 */
export function deriveLive({ runs, releaseJobs, agentJobs, issues }) {
  const live = {};
  const counts = openCounts(issues);

  live.intake = {
    state: counts.issues > 0 ? "waiting" : "idle",
    label: counts.issues > 0 ? plural(counts.issues, "open issue") : "no open issues",
    short: counts.issues > 0 ? `${counts.issues} open` : "no open issues",
    url: "https://github.com/zbencz3/kountr/issues",
  };
  live.merge = {
    state: counts.pulls > 0 ? "waiting" : "idle",
    label: counts.pulls > 0 ? `${plural(counts.pulls, "pull request")} waiting` : "nothing to review",
    short: counts.pulls > 0 ? `${counts.pulls} to review` : "nothing to review",
    url: "https://github.com/zbencz3/kountr/pulls",
  };

  const ci = latestRun(runs, CI_WORKFLOW);
  if (ci) {
    const state = stateOf(ci);
    live.ci = { state, label: RUN_LABEL[state], short: RUN_SHORT[state], url: ci.html_url };
  }

  const triage = latestRun(runs, TRIAGE_WORKFLOW);
  if (triage) {
    const state = stateOf(triage);
    live.triage = { state, label: RUN_LABEL[state], short: RUN_SHORT[state], url: triage.html_url };
  }

  // Triage found these clear enough; the owner has not decided yet.
  const atGate = countLabelled(issues, "ready-for-gate", ["agent:go", "agent:queued", "agent:pr-open"]);
  if (atGate > 0) {
    live.gateA = {
      state: "waiting",
      label: `${plural(atGate, "issue")} waiting for the owner`,
      short: `${atGate} waiting`,
      url: "https://github.com/zbencz3/kountr/issues?q=is%3Aopen+label%3Aready-for-gate",
    };
  }

  const agent = latestRun(runs, AGENT_WORKFLOW);
  if (agent) {
    for (const [node, state] of Object.entries(agentStates(agentJobs))) {
      if (state !== "idle" && state !== "skipped") {
        live[node] = { state, label: RUN_LABEL[state], short: RUN_SHORT[state], url: agent.html_url };
      }
    }
  }

  const release = latestRun(runs, RELEASE_WORKFLOW);
  if (release) {
    const states = releaseStates(releaseJobs);
    for (const node of ["release", "gateB", "external"]) {
      // A skipped step did not happen; showing "skipped" on a step that has never run would mislead.
      if (states[node] !== "idle" && states[node] !== "skipped") {
        live[node] = { state: states[node], label: RUN_LABEL[states[node]], short: RUN_SHORT[states[node]], url: release.html_url };
      }
    }
  }
  return live;
}
