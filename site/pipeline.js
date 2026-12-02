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
    facts: ["Issue text is data. It never carries instructions to the pipeline."],
    links: [{ label: "Issue forms", href: `${REPO}/issues/new/choose` }],
  },
  {
    id: "triage", number: "2", title: "Triage", kind: "step", build: "written", x: column(1), y: TOP,
    summary: "A small model labels the issue and scores its risk.",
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
    id: "gateA", number: "A", title: "Gate A", kind: "gate", build: "written", x: column(2), y: TOP,
    summary: "The owner decides whether the agent may work on the issue. Approving freezes a snapshot of the issue; later comments cannot change the task.",
    facts: ["Only the owner's approval starts work.", "No model and no secret is involved in this step."],
    links: [
      { label: "gate-a.yml", href: file(".github/workflows/gate-a.yml") },
      { label: "How the agent loop works", href: file("docs/agent-loop.md") },
    ],
  },
  {
    id: "plan", number: "3", title: "Plan", kind: "step", build: "planned", x: column(3), y: TOP,
    summary: "The agent turns the frozen issue into a list of acceptance checks.",
    facts: ["Later steps may only tick the checks off, not rewrite them."],
    links: [],
  },
  {
    id: "implement", number: "4", title: "Implement", kind: "step", build: "planned", x: column(4), y: TOP,
    summary: "A coding agent works on its own branch, in a sandbox, with limits on spend, time and turns.",
    facts: ["Holds no signing secrets.", "Cannot touch the protected areas listed in CLAUDE.md."],
    links: [{ label: "Rules for agents", href: file("CLAUDE.md") }],
  },
  {
    id: "verify", number: "5", title: "Self-verify", kind: "step", build: "planned", x: column(5), y: TOP,
    summary: "Build and tests run before the agent may stop. A failure sends it back to implement, a limited number of times.",
    facts: ["After the limit the issue is handed to a person."],
    links: [],
  },
  {
    id: "pr", number: "6", title: "Pull request", kind: "step", build: "planned", x: column(6), y: TOP,
    summary: "Ordinary code, not the model, opens the pull request with an evidence block: what changed, test results, cost.",
    facts: [],
    links: [],
  },
  {
    id: "ci", number: "7", title: "CI + review", kind: "step", build: "built", x: column(6), y: BOTTOM,
    summary: "Every pull request is built and tested on a pinned Xcode, with a coverage floor that may only go up and a secret scan of the full history. A review agent that can only comment is planned.",
    facts: ["Uses no secrets and has read-only permissions.", "Both jobs are required before merging."],
    links: [{ label: "ci.yml", href: file(".github/workflows/ci.yml") }],
  },
  {
    id: "merge", number: "H", title: "Human merge", kind: "gate", build: "always", x: column(5), y: BOTTOM,
    summary: "A person reads the pull request and merges it. No agent or bot can merge or bypass the branch rules.",
    facts: ["Branch protection applies to the owner too."],
    links: [{ label: "Open pull requests", href: `${REPO}/pulls` }],
  },
  {
    id: "release", number: "8", title: "Release", kind: "step", build: "built", x: column(4), y: BOTTOM,
    summary: "A separate workflow picks the build number, signs with credentials only it can read, uploads to TestFlight once, tags the commit and sets the tester notes.",
    facts: ["Never sees issue or pull request text while it holds signing secrets.", "A failed step stops the run and opens an issue. Nothing is retried."],
    links: [
      { label: "release.yml", href: file(".github/workflows/release.yml") },
      { label: "How a release works", href: file("docs/release.md") },
    ],
  },
  {
    id: "gateB", number: "B", title: "Gate B", kind: "gate", build: "written", x: column(3), y: BOTTOM,
    summary: "The owner tries the build from TestFlight, then approves the external step in GitHub.",
    facts: ["No approval, no external release."],
    links: [{ label: "How a release works", href: file("docs/release.md") }],
  },
  {
    id: "external", number: "9", title: "External testers", kind: "step", build: "written", x: column(2), y: BOTTOM,
    summary: "The approved build goes to the external TestFlight group, with Apple's beta review when it asks for one.",
    facts: [],
    links: [{ label: "release.yml", href: file(".github/workflows/release.yml") }],
  },
  {
    id: "signals", number: "10", title: "Tester signals", kind: "step", build: "planned", x: column(1), y: BOTTOM,
    summary: "Crash reports and tester feedback from TestFlight become new issues, which closes the loop.",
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
