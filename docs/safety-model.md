# The safety model

What the coding agent may do, what it may never touch, where a person decides, and who holds what in
each job. This is the one-page version; [agent-loop.md](agent-loop.md) and [release.md](release.md) have
the mechanics. Known gaps are listed at the end, not hidden.

## The principle: no job holds all three

A job may hold at most two of these at once:

1. **text someone else wrote** (an issue, a comment, a review, a diff, anything the agent produced);
2. **a secret** (the model key, the App's token, the signing credentials);
3. **a way to change things or reach out** (write access to the repository, an issue or a release; a
   tool that can reach the network).

Most agent incidents of 2025 and 2026 happened where one job held all three: hostile text told a model to
use its write access or leak its key. Every job in this repository is cut so that does not happen, and the
table below is checked against the workflow files by tests.

## Who holds what

| Job | Text from others | Secret | Can change or reach out |
|---|---|---|---|
| Triage: read the issue | the issue | model key | no tools; returns JSON only |
| Triage: apply labels | (validated JSON, fixed labels) | none | issues |
| Gate A: freeze the approval | the issue, as data | none | issues (one comment, labels) |
| Plan the change | the frozen task | model key | read and search tools only |
| Agent edits the code | the frozen task | model key | file tools in its working copy only; no shell, no web |
| Check the agent's changes | the agent's code (builds and runs it) | **none** | none |
| Publish the pull request | the agent's patch (never built or run here) | App token | one branch and its pull request |
| Report the outcome | (fixed sentences, checked numbers) | none | issues |
| Review agent: read | the task and the diff | model key | no tools; returns JSON only |
| Review agent: comment | (validated JSON) | none | one comment |
| Queue, redo, retry, tidy | numbers only | none | start a workflow, labels |
| Release: build and upload | **none** (only `main`'s checked-out code) | signing and App Store Connect | TestFlight |
| Status page | issue titles, cleaned, as data | none | publishes a JSON file |

Two jobs carry the model key next to text from others; neither can act on anything. The one job that runs
the agent's code holds no secret at all. The release never sees issue or pull request text.

## What the agent may never touch

The agent's change is refused **before it is built or pushed** if it touches any of these
([`protected_paths.py`](../scripts/pipeline/protected_paths.py)):

- **Purchases:** `PurchaseManager`, `ProGate`, the paywall, any `.storekit` file.
- **App lock:** `BiometricsManager`, the lock screen.
- **Data models:** `Shared/Models/`, the model container. A change there alters the CloudKit schema for
  every installed copy.
- **Signing and capabilities:** entitlements, `Info.plist`, `project.yml`.
- **The pipeline itself:** `.github/`, `scripts/`, `site/`.
- **The agent's own rules, in any folder:** `.claude/`, `CLAUDE.md`, `AGENTS.md`, `.mcp.json`.
- **Licence, dependencies, repository configuration.**
- **More than 30 files**, symbolic links and submodules.

Editing an existing test is allowed but reported in the pull request, because weakening a test is the
cheapest way to make a check pass. The check reads git's NUL-separated output, ignores case, and is run
again in CI on the agent's pull request with the script from `main`, not from the pull request.

## Where a person decides

| Moment | Who | How |
|---|---|---|
| Work starts on an issue | the owner | the `agent:go` label (anyone else's label is removed) |
| The change is accepted | the owner | approves and merges the pull request; the agent cannot (a GitHub rule, below) |
| A build reaches testers | the owner | starts the release |
| External testers get it | the owner | approves the `testflight-external` environment (Gate B) |
| An issue mentions a protected area | the owner | triage hands it over (`needs-human`), whatever the model says |

Gates A and B can also be decided from an optional n8n form. It acts through the GitHub API with the owner's
token, only on a gate GitHub reports as waiting, and no model runs in it: see [n8n-gates.md](n8n-gates.md).

## The merge rule

`main` takes changes only through pull requests with the required checks green (branch protection, admins
included), and a repository ruleset ("main: an approval for every change", since 2026-12-03) requires one
approving review, with stale approvals dismissed when new commits arrive. Only the repository admin role may
bypass that approval, and only by merging a pull request. The agent's GitHub App is the author of its pull
requests, so it can neither approve nor bypass: an agent change reaches `main` only through the owner.

## How untrusted text is handled

- **Frozen at approval.** The task is snapshotted when the owner approves, with a hash. Every later step
  reads the snapshot and checks the hash; later edits and comments are ignored.
- **Cleaned.** HTML comments, hidden blocks, invisible and direction-changing characters, and Markdown that
  renders as nothing are removed, so the model sees what a reader of the page sees.
- **Fenced.** In a prompt, outside text sits between tags with a random name it cannot predict or close,
  and the prompt says it is data, not instructions.
- **Never interpolated into a shell.** Workflow expressions that carry text are passed as environment
  variables; only numbers that were checked against a pattern are used directly.
- **The agent's own words** are shown in the pull request inside a code fence they cannot close.

## Limits

- **Spend:** $1.00 per run by default (`AGENT_BUDGET_USD`), passed to Claude Code as a hard cap; a second
  attempt only gets what the first left. Triage and review cost a fraction of a cent.
- **Turns and time:** 40 turns, 20 minutes per attempt, at most two attempts.
- **One agent at a time,** through a queue that never drops an approval.
- **Kill switch:** `gh variable set AGENT_ENABLED --body false` stops every agent workflow at its first job.

## Supply chain

- Every GitHub Action is pinned to a commit, checked on every pull request.
- Claude Code, the Python client and every downloaded tool are pinned to a version; tools are checked
  against a SHA-256.
- The full history is scanned for secrets on every pull request; push protection is on.

## Known gaps

- **No network limits on the runners.** The agent's tools cannot reach the network, but the machine can.
  On macOS runners egress can only be audited, not blocked.
- **One model key for triage, the agent and the review agent.** Separate keys with separate spend limits
  are planned.
- **The review agent is not calibrated.** Its verdicts have not been compared with the owner's reviews yet;
  it is advice, and says so.
- **Triage's protected-word rule is blunt.** It sends harmless issues to a person now and then; the hard
  protection is the path check above, not triage.
