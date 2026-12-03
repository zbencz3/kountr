// The pipeline as data: what each step is, whether it exists yet, and where it sits on the canvas.
// `build` is edited by hand when a phase lands: built, written (exists, has not run yet) or planned.
// Gates are decisions only a person can make.

const REPO = "https://github.com/zbencz3/kountr";
const file = (path) => `${REPO}/blob/main/${path}`;

export const NODE = { width: 170, height: 78 };
export const CANVAS = { width: 1480, height: 500 };

const column = (index) => 40 + 205 * index;
const TOP = 110;
const BOTTOM = 350;

export const NODES = [
  {
    id: "intake", number: "1", title: "Intake", kind: "step", build: "built", x: column(0), y: TOP,
    summary: "Work arrives through issue forms for bugs, features, chores and text or colour changes. Blank issues are off.",
    next: "Open an issue with one of the forms. Nothing else: triage starts by itself within a minute.",
    facts: ["Issue text is data. It never carries instructions to the pipeline."],
    links: [{ label: "Issue forms", href: `${REPO}/issues/new/choose` }],
  },
  {
    id: "triage", number: "2", title: "Triage", kind: "step", build: "built", x: column(1), y: TOP,
    summary: "A small model labels the issue and scores its risk.",
    next: "Wait about a minute. If triage asks questions (needs-info), answer by editing the issue; if it says needs-human, the issue is yours to handle.",
    facts: [
      "No tools, no write access: it returns JSON and ordinary code applies the labels.",
      "An issue that mentions a protected area goes to a person, whatever the model says.",
    ],
    links: [
      { label: "triage.yml", href: file(".github/workflows/triage.yml") },
      { label: "How the agent loop works", href: file("docs/agent-loop.md") },
    ],
  },
  {
    id: "gateA", number: "A", title: "Gate A", kind: "gate", build: "built", x: column(2), y: TOP,
    summary: "The owner decides whether the agent may work on the issue. Approving freezes a snapshot of the issue; later comments cannot change the task.",
    next: "Read the issue and triage's comment, then add the agent:go label to start the agent, or decide it from the n8n form. For a feature with several parts, add spec:go instead. To decline, do nothing.",
    facts: ["Only the owner's approval starts work.", "No model and no secret is involved in this step."],
    links: [
      { label: "gate-a.yml", href: file(".github/workflows/gate-a.yml") },
      { label: "How the agent loop works", href: file("docs/agent-loop.md") },
    ],
  },
  {
    id: "plan", number: "3", title: "Plan", kind: "step", build: "written", x: column(3), y: TOP,
    summary: "For medium and large issues, the agent first reads the code and posts a short plan on the issue before any code is written: the approach, the files, what done means, the tests.",
    next: "Nothing to do. The plan appears as a comment on the issue; read it if you like, it does not wait for you.",
    facts: [
      "Read and search tools only: nothing is edited, built or run while planning.",
      "The plan is guidance. It cannot widen the task or what may be touched.",
    ],
    links: [{ label: "How the agent loop works", href: file("docs/agent-loop.md") }],
  },
  {
    id: "implement", number: "4", title: "Implement", kind: "step", build: "built", x: column(4), y: TOP,
    summary: "A coding agent edits files, with limits on spend, time, turns and attempts. Nothing it writes is built or run in this job; its work leaves as a patch file and a hash.",
    next: "Nothing to do. The agent is editing; a run usually takes a few minutes. If it ends without a pull request, the issue gets a comment saying why.",
    facts: [
      "File tools only: no shell, no web access.",
      "Cannot push or write to the repository, and holds no signing secrets.",
      "A patch that touches a protected area is stopped before it is pushed.",
    ],
    links: [
      { label: "Rules for agents", href: file("CLAUDE.md") },
      { label: "How the agent loop works", href: file("docs/agent-loop.md") },
    ],
  },
  {
    id: "verify", number: "5", title: "Self-verify", kind: "step", build: "built", x: column(5), y: TOP,
    summary: "A separate job applies the agent's patch to a clean checkout, refuses protected paths, then builds and runs the unit tests. On a failure the agent gets one more attempt inside the same budget.",
    next: "Nothing to do. The build and tests run without secrets. A failure gives the agent one more attempt; after that the issue is handed to you.",
    facts: [
      "This job holds no secret of any kind, because it runs code the agent wrote.",
      "After the limit the issue is handed to a person.",
    ],
    links: [{ label: "verify.sh", href: file("scripts/pipeline/verify.sh") }],
  },
  {
    id: "pr", number: "6", title: "Pull request", kind: "step", build: "built", x: column(6), y: TOP,
    summary: "Ordinary code, not the model, opens the pull request with its evidence: the approved task, what changed, the checks that ran, and the run's cost.",
    next: "Nothing to do yet. CI and the review agent start on the pull request by themselves.",
    facts: ["Edits to existing tests are called out for the reviewer."],
    links: [{ label: "How the agent loop works", href: file("docs/agent-loop.md") }],
  },
  {
    id: "ci", number: "7", title: "CI + review", kind: "step", build: "built", x: column(6), y: BOTTOM,
    summary: "Every pull request is built and tested on a pinned Xcode, with a coverage floor that may only go up and a secret scan of the full history. On the agent's pull requests a second model compares the change with the approved task and comments.",
    next: "Wait for the checks to go green, then read the review agent's comment on the pull request.",
    facts: [
      "CI uses no secrets and has read-only permissions. Both jobs are required before merging.",
      "The review agent can only comment. It cannot approve.",
    ],
    links: [
      { label: "ci.yml", href: file(".github/workflows/ci.yml") },
      { label: "review.yml", href: file(".github/workflows/review.yml") },
    ],
  },
  {
    id: "merge", number: "H", title: "Human merge", kind: "gate", build: "always", x: column(5), y: BOTTOM,
    summary: "A person reads the pull request and merges it. No agent or bot can merge or bypass the branch rules.",
    next: "Open the pull request and read the evidence and screenshots. Merge it (Create a merge commit), or review with Request changes to send it back to the agent.",
    facts: ["Branch protection applies to the owner too."],
    links: [{ label: "Open pull requests", href: `${REPO}/pulls` }],
  },
  {
    id: "release", number: "8", title: "Release", kind: "step", build: "built", x: column(4), y: BOTTOM,
    summary: "A separate workflow picks the build number, signs with credentials only it can read, uploads to TestFlight once, tags the commit and sets the tester notes.",
    next: "When testers should get the change: Actions, Release, Run workflow on main. Internal TestFlight testers have it in about six minutes.",
    facts: ["Never sees issue or pull request text while it holds signing secrets.", "A failed step stops the run and opens an issue. Nothing is retried.", "Started by the owner on GitHub (Run workflow). Merging alone does not release."],
    links: [
      { label: "Start a release (owner, on GitHub)", href: `${REPO}/actions/workflows/release.yml` },
      { label: "release.yml", href: file(".github/workflows/release.yml") },
      { label: "How a release works", href: file("docs/release.md") },
    ],
  },
  {
    id: "gateB", number: "B", title: "Gate B", kind: "gate", build: "written", x: column(3), y: BOTTOM,
    summary: "The owner tries the build from TestFlight, then approves the external step on GitHub or from the n8n form.",
    next: "Try the build in TestFlight. Then open the waiting release run and approve the testflight-external deployment (Review deployments), or decide it from the n8n form. Reject to keep the build internal.",
    facts: ["No approval, no external release."],
    links: [{ label: "How a release works", href: file("docs/release.md") }],
  },
  {
    id: "external", number: "9", title: "External testers", kind: "step", build: "written", x: column(2), y: BOTTOM,
    summary: "The approved build goes to the external TestFlight group, with Apple's beta review when it asks for one.",
    next: "Nothing to do. The build goes to the external group; the first build of a version waits for Apple's beta review, usually a day.",
    facts: [],
    links: [{ label: "release.yml", href: file(".github/workflows/release.yml") }],
  },
  {
    id: "signals", number: "10", title: "Tester signals", kind: "step", build: "planned", x: column(1), y: BOTTOM,
    summary: "Crash reports and tester feedback from TestFlight become new issues, which closes the loop.",
    next: "Not built yet. Tester feedback reaches the repository as issues you open yourself.",
    facts: ["Tester screenshots and emails are never posted in public issues."],
    links: [],
  },
];

// from, to, and how the connection is drawn.
export const EDGES = [
  ["intake", "triage"], ["triage", "gateA"], ["gateA", "plan"], ["plan", "implement"],
  ["implement", "verify"], ["verify", "implement", "retry"], ["verify", "pr"], ["pr", "ci"],
  ["ci", "merge"], ["merge", "release"], ["release", "gateB"], ["gateB", "external"],
  ["external", "signals"], ["signals", "intake", "loop"],
];

// The same, short enough for a node on the canvas.
export const BUILD_SHORT = { built: "built", written: "not run yet", planned: "planned", always: "a person decides" };

export const BUILD_LABEL = {
  built: "built",
  written: "written, not run yet",
  planned: "planned",
  always: "always a person",
};
