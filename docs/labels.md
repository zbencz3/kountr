# Label cheatsheet

Most labels are set by the pipeline. **You add only three**, and each one is a decision.

## The three you add

| Add | To | When | What happens |
|---|---|---|---|
| **`agent:go`** | an issue triage marked `ready-for-gate` | you want the agent to do it | Gate A: the issue is frozen as it reads now, joins the queue, and the agent opens a pull request |
| **`spec:go`** | a feature with several parts | you want it broken into tasks first | the pipeline proposes up to six tasks in a comment; nothing is created yet |
| **`spec:approved`** | the same feature, after reading the proposal | the tasks look right | the tasks become issues under the feature; approve each with `agent:go` |

**To decline**, do nothing (no `agent:go` means no work) or close the issue. `agent:rejected` exists as a
marker you may add for your own record; nothing in the pipeline reads it.

Only **your** labels count. Anyone else's `agent:go`, `spec:go` or `spec:approved` is removed with a note, and
on a public repository only people you give access to can add labels at all.

## Other things only you do

| Do | Where | What happens |
|---|---|---|
| Merge | the agent's pull request | the change is on `main`; the issue closes |
| **Request changes** (a review, not a comment) | the agent's pull request | the agent revises the same pull request, at most twice |
| Run **Release** | Actions → Release → Run workflow, on `main` | a build goes to internal testers |
| Approve **testflight-external** | the waiting release run | Gate B: the build goes to external testers |

Gates A and B can also be decided from the [n8n form](n8n-gates.md).

## The labels the pipeline sets (you don't add these)

| Label | Means |
|---|---|
| `type:…` | Set by the issue form: bug, feature, chore, copy |
| `triaged` | Triage has read the issue |
| `ready-for-gate` | Clear enough to start; waiting for your `agent:go` |
| `needs-info` | Triage asked a question; answer by editing the issue |
| `needs-human` | Not for the agent: a protected area, high risk, or triage failed |
| `area:…`, `size:…`, `risk:…` | Triage's reading of the issue |
| `agent:queued` | Approved and frozen; waiting for its turn |
| `agent:pr-open` | The agent's pull request is open |
| `agent:revise` | You requested changes; the revision is queued |
| `from-spec` | A task created from a feature breakdown |
| `released` | The change is in a TestFlight build |
| `weekly-report` | The pipeline's weekly report issue |

## Who can start what, on a public repository

| Anyone can | What it causes |
|---|---|
| Open an issue | Triage reads it (a model with no tools that cannot change code; a fraction of a cent) and comments. **Nothing else runs until you add `agent:go`.** |
| Comment | Nothing. No workflow acts on comments; the agent reads only the task frozen at your approval |
| Open a pull request from a fork | CI waits for your approval (every outside contributor), and gets no secrets. The review agent never runs on forks |

Everything else (approving work, breakdowns, revisions, releases, Gate B) checks that it is you. The full
rules are in the [safety model](safety-model.md); stopping everything is one command in
[operating.md](operating.md#turn-the-agent-on-and-off).
