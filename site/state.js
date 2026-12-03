// Turns GitHub's runs, jobs and issues (as published in status.json) into a state for each node on the canvas.
// Pure functions only: no network, no DOM. Tested in site/tests/state.test.mjs.

export const RELEASE_WORKFLOW = "Release";
export const CI_WORKFLOW = "CI";
export const TRIAGE_WORKFLOW = "Triage";
export const AGENT_WORKFLOW = "Gate A and agent run";

// Job names in gate-a.yml and agent-attempt.yml, and the canvas node each one lights up. The jobs of
// an attempt are reported as "Attempt 1 / <name>", so names are matched by their ending.
export const FREEZE_JOB = "Freeze the approved issue";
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

// A workflow with a `run-name` reports that as the run's name, so those are matched by their file.
const WORKFLOW_FILES = { [AGENT_WORKFLOW]: ".github/workflows/gate-a.yml" };

/** Whether a run belongs to the workflow with this name. */
export const isRunOf = (run, workflowName) => run.name === workflowName || (run.path !== undefined && run.path === WORKFLOW_FILES[workflowName]);

/**
 * The newest run of a workflow. Runs that did nothing are passed over: every push to main creates a
 * Release run whose jobs are all skipped until releases on merge are switched on.
 */
export function latestRun(runs, workflowName) {
  const ofWorkflow = (runs ?? [])
    .filter((run) => isRunOf(run, workflowName))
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

// The order an issue travels through the pipeline. Used to say what is behind it and what is ahead.
export const FLOW = ["intake", "triage", "gateA", "plan", "implement", "verify", "pr", "ci", "merge", "release", "gateB", "external", "signals"];
export const TURN_JOB = "Is it this issue's turn?";
const AGENT_STEPS = [[FREEZE_JOB, "gateA"], [TURN_JOB, "gateA"], ["Plan the change", "plan"], ["Agent edits the code", "implement"],
  ["Check the agent's changes", "verify"], ["Check the patch and open the pull request", "pr"]];

const labelsOf = (item) => (item.labels ?? []).map((label) => (typeof label === "string" ? label : label.name));
const issueNumber = (run) => Number((String(run?.display_title ?? "").match(/#(\d+)/) ?? [])[1]) || null;
const matches = (job, name) => job.name === name || job.name.endsWith(` / ${name}`);

/**
 * The agent run to show. Several can be going at once: one does the work, and each later approval
 * starts a short run that finds its issue is not at the front of the queue and ends. The oldest run
 * still going is the one doing the work. With none going, it is the newest.
 */
export function agentRunToShow(runs) {
  const going = (runs ?? []).filter((run) => isRunOf(run, AGENT_WORKFLOW) && run.status !== "completed")
    .sort((a, b) => new Date(a.run_started_at ?? a.created_at) - new Date(b.run_started_at ?? b.created_at))[0];
  return going ?? latestRun(runs, AGENT_WORKFLOW);
}

const openIssues = (issues) => (issues ?? []).filter((item) => !item.pull_request);
const atGateA = (item) => {
  const names = labelsOf(item);
  return names.includes("ready-for-gate") && !["agent:go", "agent:queued", "agent:pr-open"].some((name) => names.includes(name));
};

/** Where the agent run that is going has got to, or null when none is going. */
function agentRow({ runs, agentJobs, issues }) {
  const open = openIssues(issues);
  const agent = agentRunToShow(runs);
  if (!agent || agent.status === "completed") return null;
  // Runs started before the workflow named itself after the issue: fall back to the approved issue.
  const issue = issueNumber(agent) ?? open.find((item) => ["agent:queued", "agent:go"].some((name) => labelsOf(item).includes(name)))?.number ?? null;
  const title = open.find((item) => item.number === issue)?.title ?? "";
  for (const [name, node] of AGENT_STEPS) {
    // The last matching job wins: a second attempt comes after the first in the list.
    const job = [...(agentJobs ?? [])].reverse().find((candidate) => matches(candidate, name));
    if (job && job.status !== "completed") {
      const queued = job.status === "queued" || job.status === "waiting" || job.status === "pending";
      return { issue, title, node, state: "running", detail: queued ? "waiting for a runner" : "running now", url: agent.html_url };
    }
  }
  return { issue, title, node: "pr", state: "running", detail: "finishing", url: agent.html_url };
}

const PULLS_PAGE = "https://github.com/zbencz3/kountr/pulls";

/** Steps where the owner acts. While one of them waits, tapping it goes to where the owner acts. */
export const OWNER_STEPS = ["gateA", "merge", "release", "gateB"];

/** An issue whose pull request is open: its checks, then the owner's merge. */
function pullRequestRow(item, runs, pulls) {
  const issue = item.number;
  // Where the owner reviews it: the pull request itself, when the status file names it.
  const pull = (pulls ?? []).find((candidate) => candidate.head === `agent/issue-${issue}`);
  const ci = (runs ?? []).filter((run) => run.name === CI_WORKFLOW && run.head_branch === `agent/issue-${issue}`)
    .sort((a, b) => new Date(b.run_started_at ?? b.created_at) - new Date(a.run_started_at ?? a.created_at))[0];
  const base = { issue, title: item.title ?? "", url: ci?.html_url ?? item.html_url };
  if (ci && ci.status !== "completed") return { ...base, node: "ci", state: "running", detail: "checks running" };
  if (ci && stateOf(ci) === "failed") return { ...base, node: "ci", state: "failed", detail: "checks failed" };
  return { ...base, url: pull?.html_url ?? base.url, node: "merge", state: "waiting", short: "needs your review", detail: "waiting for the owner's review" };
}

const gateRow = (item) => ({ issue: item.number, title: item.title ?? "", node: "gateA", state: "waiting", short: "needs approval",
  detail: "waiting for the owner's approval", url: item.html_url });

/**
 * The one issue the pipeline is working on right now, and the step it is at:
 * { issue, title, node, state, detail, url }, or null when nothing is in flight. `detail` is for the line
 * above the canvas; `short`, when given, is the same thing cut to fit inside a node.
 *
 * In order: an agent run that has not finished; else an issue whose pull request is open (its CI, then
 * the owner's merge); else an issue triage cleared that waits for the owner at Gate A.
 */
export function findFocus({ runs, agentJobs, issues, pulls }) {
  const open = openIssues(issues);
  const agent = agentRow({ runs, agentJobs, issues });
  if (agent) return agent;
  // Not one that is back in the queue: its pull request is being replaced, there is nothing to review yet.
  const withPullRequest = open.filter((item) => labelsOf(item).includes("agent:pr-open") && !labelsOf(item).includes("agent:queued"))
    .sort((a, b) => b.number - a.number)[0];
  if (withPullRequest) return pullRequestRow(withPullRequest, runs, pulls);
  const atGate = open.filter(atGateA).sort((a, b) => a.number - b.number)[0];
  return atGate ? gateRow(atGate) : null;
}

/**
 * Every issue that is somewhere in the pipeline, one row each, oldest issue first. A row has the shape
 * findFocus returns, so the canvas can follow any of them.
 *
 * An approved issue that waits for the agent says how many are ahead of it. The order of that queue is
 * the time each issue was approved (`queued_at` in the status file), as in scripts/pipeline/agent_queue.py.
 */
export function inFlight({ runs, agentJobs, issues, pulls }) {
  const open = openIssues(issues);
  const working = agentRow({ runs, agentJobs, issues });
  const queue = open.filter((item) => labelsOf(item).includes("agent:queued"))
    .sort((a, b) => String(a.queued_at ?? "9999").localeCompare(String(b.queued_at ?? "9999")) || a.number - b.number)
    .map((item) => item.number);
  const rows = working ? [working] : [];
  for (const item of open) {
    if (working && item.number === working.issue) continue;
    const names = labelsOf(item);
    // Queued wins over an open pull request: main overtook that pull request and the change is being made again.
    if (names.includes("agent:pr-open") && !names.includes("agent:queued")) rows.push(pullRequestRow(item, runs, pulls));
    else if (names.includes("agent:queued")) {
      // The issue being worked on is still in the queue, at its front; if the run's issue is unknown, count it too.
      const ahead = queue.indexOf(item.number) + (working && !queue.includes(working.issue) ? 1 : 0);
      // It waits in front of the agent's first step, so nothing after Gate A is shown as done.
      // A revision after the owner asked for changes waits in the same queue.
      const what = names.includes("agent:revise") ? "revision after your review" : "approved";
      rows.push({ issue: item.number, title: item.title ?? "", node: "plan", state: "waiting",
        short: ahead > 0 ? `queued, ${ahead} ahead` : "next in the queue",
        detail: ahead > 0 ? `${what}; queued for the agent, ${ahead} ahead of it` : `${what}; next in the queue for the agent`, url: item.html_url });
    } else if (atGateA(item)) rows.push(gateRow(item));
  }
  return rows.sort((a, b) => (a.issue ?? 0) - (b.issue ?? 0));
}

/**
 * Re-read the canvas for one issue: steps behind it are done, its own step is current, steps ahead are
 * up next. Without this, each node shows the last run of its own workflow, which mixes several issues.
 * A node where something else waits for the owner (another issue at a gate, a pull request to review)
 * keeps saying so, and the intake counter is left alone.
 */
export function followIssue(live, focus) {
  if (!focus) return live;
  const at = FLOW.indexOf(focus.node);
  const followed = { ...live };
  FLOW.slice(1, FLOW.indexOf("release") + 1).forEach((node) => { // Gate B and beyond belong to a release
    const index = FLOW.indexOf(node);
    const was = live[node];
    if (index === at) {
      followed[node] = { state: focus.state, short: focus.short ?? focus.detail, label: `issue #${focus.issue}: ${focus.detail}`, url: focus.url, current: true };
    } else if (was?.state === "waiting") {
      followed[node] = was;
    } else if (index < at) {
      const skipped = was?.short?.startsWith("skipped");
      followed[node] = skipped ? { ...was, behind: true }
        : { state: "passed", short: was?.state === "passed" ? was.short : "done", label: `done for issue #${focus.issue}`, url: was?.url ?? focus.url, behind: true };
    } else if (node === "release" && was?.state === "running") {
      // A release under way is its own story: following an issue must not hide it behind "up next".
      followed[node] = was;
    } else {
      followed[node] = { state: "idle", short: "up next", label: `not reached yet for issue #${focus.issue}`, ahead: true };
    }
  });
  // The issue was filed, so intake is behind it; the counter of open issues stays as the text.
  followed.intake = { ...(live.intake ?? { short: "filed" }), state: "passed", label: `issue #${focus.issue} was filed`, behind: true };
  // Steps after the release are not reached either. They keep their own text ("not run yet", "planned");
  // one that is busy with an earlier release keeps its state.
  FLOW.slice(FLOW.indexOf("release") + 1).forEach((node) => {
    const was = live[node];
    if (!was || was.state === "idle") followed[node] = { ...was, state: "idle", label: was?.label ?? `not reached yet for issue #${focus.issue}`, ahead: true };
  });
  return followed;
}

/** The newest agent run that has finished: { issue, state, url, at }, for the line shown when nothing is in flight. */
export function lastAgentRun(runs) {
  const run = latestRun((runs ?? []).filter((candidate) => candidate.status === "completed"), AGENT_WORKFLOW);
  return run ? { issue: issueNumber(run), state: stateOf(run), url: run.html_url, at: run.run_started_at ?? run.created_at } : null;
}

// Where the owner starts a release: GitHub's own page for the workflow, behind the owner's login.
export const RELEASE_START = "https://github.com/zbencz3/kountr/actions/workflows/release.yml";

/**
 * A release worth starting: main has changes in the app that the newest build does not, and no release
 * is under way. { tag, build }, or null.
 */
export function releaseOffer({ unreleased, runs }) {
  if (!unreleased?.app_changed || !(unreleased.commits > 0)) return null;
  const release = latestRun(runs, RELEASE_WORKFLOW);
  if (release && release.status !== "completed") return null;
  return { tag: unreleased.tag, build: (String(unreleased.tag).match(/build(\d+)$/) ?? [])[1] ?? "" };
}

/** Show the offer on the release step, unless that step is busy telling an issue's story. */
export function withReleaseOffer(live, offer) {
  if (!offer || live.release?.current || live.release?.ahead) return live;
  return { ...live, release: { state: "waiting", short: "ready to release", label: `main has changes testers do not have yet (last build ${offer.build})`, url: RELEASE_START } };
}

/**
 * A release that is under way, as a row for the list of what is in flight: building and uploading,
 * waiting for the owner at Gate B, or going out to external testers. null when none is.
 */
export function releaseRow({ runs, releaseJobs }) {
  const release = latestRun(runs, RELEASE_WORKFLOW);
  if (!release || release.status === "completed") return null;
  const states = releaseStates(releaseJobs ?? []);
  const row = { issue: null, title: "Release to TestFlight", url: release.html_url };
  if (states.gateB === "waiting") return { ...row, node: "gateB", state: "waiting", short: "needs approval", detail: "waiting for the owner's approval to offer it to external testers" };
  if (states.external === "running") return { ...row, node: "external", state: "running", detail: "going out to external testers" };
  return { ...row, node: "release", state: "running", detail: "building, signing and uploading" };
}

/** What the page draws: each node's own state, re-read for one issue in flight when there is one. */
export function deriveCanvas(data) {
  const focus = findFocus(data);
  return { live: followIssue(deriveLive(data), focus), focus };
}

/** The same, for an issue the reader picked from the list; null once that issue has left the pipeline. */
export function canvasFor(data, issue) {
  const focus = inFlight(data).find((row) => row.issue === issue);
  return focus ? { live: followIssue(deriveLive(data), focus), focus } : null;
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
    // One pull request: straight to it. Several: the list.
    url: counts.pulls === 1 ? ((issues ?? []).find((item) => item.pull_request)?.html_url ?? PULLS_PAGE) : PULLS_PAGE,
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

  const agent = agentRunToShow(runs);
  if (agent) {
    // The gate itself is a person's decision; the freeze job only records it.
    const frozen = stateOf((agentJobs ?? []).find((job) => job.name === FREEZE_JOB));
    if (frozen === "passed") live.gateA = { state: frozen, label: "last approval recorded", short: "approved", url: agent.html_url };
    else if (frozen === "failed") live.gateA = { state: frozen, label: RUN_LABEL.failed, short: RUN_SHORT.failed, url: agent.html_url };

    for (const [node, state] of Object.entries(agentStates(agentJobs))) {
      if (state === "idle") continue;
      if (node === "plan" && state === "skipped") {
        // Small issues go straight to the change. Saying so beats looking as if the step never works.
        live.plan = { state: "idle", label: "skipped for the last issue (small)", short: "skipped: small issue", url: agent.html_url };
      } else if (state !== "skipped") {
        live[node] = { state, label: RUN_LABEL[state], short: RUN_SHORT[state], url: agent.html_url };
      }
    }
  }

  // Triage found these clear enough and the owner has not decided yet. This outranks the last approval:
  // something waiting for a person is what the canvas should show.
  const atGate = countLabelled(issues, "ready-for-gate", ["agent:go", "agent:queued", "agent:pr-open"]);
  if (atGate > 0) {
    live.gateA = {
      state: "waiting",
      label: `${plural(atGate, "issue")} waiting for the owner`,
      short: `${atGate} waiting`,
      url: "https://github.com/zbencz3/kountr/issues?q=is%3Aopen+label%3Aready-for-gate",
    };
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

/**
 * What the details panel says to do for a step. "Needs you" when the step failed for what is being followed;
 * "What happens now" while the pipeline is working there (on one of the owner's steps too: a release building
 * or Gate A freezing is not a moment to act); "Your move now" only when one of the owner's steps is waiting
 * for them; otherwise the general instruction. `current` is the step's entry on the canvas (or undefined).
 */
export function nextStep(node, current) {
  const owners = OWNER_STEPS.includes(node.id);
  const arrives = ["release", "gateB", "external"].includes(node.id) ? "a release" : "an issue";
  const state = current?.state;
  const here = Boolean(current) && !current.behind && !current.ahead
    && (current.current === true || state === "waiting" || state === "running" || state === "failed");
  const url = here && current.url ? current.url : null;
  if (!here) return { title: `When ${arrives} gets here`, yours: owners, here, text: node.next, url, linkLabel: "Open it on GitHub" };
  if (state === "failed") {
    return { title: "Needs you", yours: true, here, url, linkLabel: "Open it on GitHub",
      text: "This step failed. Open it on GitHub to see why: the issue or the run says what happened and what is next." };
  }
  if (state === "running") {
    return { title: "What happens now", yours: false, here, url, linkLabel: "Follow it on GitHub",
      text: owners ? "The pipeline is working on this step. Nothing to do until it finishes." : node.next };
  }
  if (owners) return { title: "Your move now", yours: true, here, text: node.next, url, linkLabel: "Open it on GitHub" };
  return { title: "What happens now", yours: false, here, text: node.next, url, linkLabel: "Follow it on GitHub" };
}
