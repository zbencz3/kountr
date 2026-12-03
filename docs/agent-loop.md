# The agent loop

How an issue becomes work for the coding agent, and what stops an issue from steering the pipeline.
This page grows as the steps land. Built so far: **triage**, **Gate A**, and the **coding agent's run**
(plan, implement, self-verify and the pull request with its evidence), and the **review agent**.

## Triage (step 2)

Workflow: [`triage.yml`](../.github/workflows/triage.yml). Code: [`scripts/pipeline/triage.py`](../scripts/pipeline/triage.py).

When an issue is opened, a small model reads it once and answers with a JSON object: type, area, size,
risk, whether it is clear enough to start, and at most two questions. Ordinary code does everything else.

| Job | Holds | Cannot |
|---|---|---|
| Read the issue | the model key, the issue text | write anywhere: its token is read-only, and the model has no tools |
| Label and comment | permission to label and comment | reach the model: it has no key |

What keeps an issue from talking its way through:

- **The issue is cleaned first** ([`sanitize.py`](../scripts/pipeline/sanitize.py)): HTML comments, hidden
  blocks, Markdown that renders as nothing, invisible and direction-changing characters and control
  sequences are removed, and the text is fenced in a tag with a random name. The aim is that the model
  sees what a reader of the issue page sees.
- **Triage records what it read.** Its comment carries a hash of the cleaned text, which Gate A checks.
- **The model's answer is data.** Each field must be one of a fixed list of values, or the whole answer
  is discarded and the issue goes to a person. A label the model invents never reaches the issue.
- **The pipeline's own word list has the last say.** An issue that mentions purchases, iCloud sync or
  the data models, app lock, signing or secrets, or the pipeline's own files is marked `needs-human`
  even if the model called it low risk.
- **The comment is written by code.** The two free-text fields (a one-line summary and the questions)
  are reduced to plain text: no links, no mentions, no markup, capped in length.
- **Nothing here starts work.** The best outcome of triage is the label `ready-for-gate`.

Outcomes: `ready-for-gate`, `needs-info` (with the questions), or `needs-human` (with the reason). If the
model call fails or is refused, the issue is marked `needs-human` and the comment carries the technical
reason in full.

Cost: one request to the smallest current model per issue, a few hundredths of a cent. The comment and
the run summary show the measured cost of each run.

## Gate A (the owner's approval)

Workflow: [`gate-a.yml`](../.github/workflows/gate-a.yml). Code: [`scripts/pipeline/snapshot.py`](../scripts/pipeline/snapshot.py).

Work starts only when the owner adds the label `agent:go`. No model runs at this step and no secret is used.

- **Only the owner counts.** If anyone else adds the label, it is removed and a comment says why.
- **The task is frozen.** The cleaned title and body are written into a comment together with their
  SHA-256. The text is taken from the event that carried the label, so it is the issue as it was at that
  moment. Every later step reads the task from that comment; it never reads the live issue or its other
  comments. Editing the issue after approval changes nothing.
- **It must be the text triage read.** If the issue was edited after triage, the label is removed and a
  comment asks for triage to be run again first.
- **Only the pipeline's own comment is trusted.** The agent's task is read from the newest snapshot that
  the Actions bot wrote. It must match its own hash and be the one approved in this run; if the newest
  one is damaged the run stops, it does not fall back to an older one. A comment by someone else that
  imitates a snapshot is ignored.

### Several approved issues: the queue

Code: [`scripts/pipeline/agent_queue.py`](../scripts/pipeline/agent_queue.py).

One agent works at a time, and no approval is lost.

- **The queue lives on the issues.** An approved issue carries `agent:queued` until the run that works
  on it ends, whatever the outcome.
- **Oldest approval first.** The order is the time the label was put on, as GitHub recorded it. A new
  approval always joins at the back, so the front never changes under a run that is working.
- **Only the front runs.** Each approval starts a run that freezes the task and then asks one question:
  is this issue at the front? If not, the run ends there and the issue stays queued.
- **Each run starts the next.** When a run that did the agent's work ends, a job that holds one
  permission (start a workflow) and one number starts the run for the issue now at the front. That run
  checks for itself that the issue is approved and unchanged.
- **Approving the same issue twice** does not run it twice: the older run keeps the work.

Why not GitHub's own "one at a time" setting: it keeps one job waiting and cancels it when another
arrives, so three approvals close together lost the middle one. That setting is still on the agent's
job as a second line.

If the queue ever stands still (an issue at the front whose run was cancelled before it could report),
start that issue by hand; the command is in the [operating guide](operating.md).

## The plan (step 3)

Code: [`scripts/pipeline/planning.py`](../scripts/pipeline/planning.py). A job in `gate-a.yml`.

For issues that triage sized as medium or large, the agent first reads the code and says how the change
will be made: the approach, the files, what "done" means as a checklist, the tests, and what to watch
for. The plan is posted on the issue **before any code is written**, and handed to the attempt as
guidance. Small issues skip this step: a plan for a one-line change costs more than it saves.

- **The agent can look, not touch.** Read and search tools only, in restricted mode; nothing is edited,
  built or run in that job. A second job with no secret posts the comment.
- **The answer is data.** Only a JSON object with the expected fields is accepted; every string is
  cleaned and capped; the comment is written by code. The attempt uses the plan only if its hash is the
  one the plan job put out.
- **A plan that cannot be made does not stop the change.** The comment says so and the attempt runs
  without one.
- **The plan cannot widen the task.** The attempt is told to follow it where it is right, and that it
  changes neither the task nor what may be touched.
- **Its cost comes out of the run's budget** (at most $0.30 of the default $1.00).

The owner sees the plan on the issue while the attempt runs; it is not a second approval. Rehearsed once
on a developer machine (2026-12-02) with a medium task ("weekly totals on the detail screen"): 7 turns,
$0.09 on `claude-sonnet-5-5`, and a plan that named the right files and pointed out that the new section
would sit inside a Pro-only part of the screen.

## The agent's run (steps 4 to 6)

Workflows: [`gate-a.yml`](../.github/workflows/gate-a.yml) and the reusable
[`agent-attempt.yml`](../.github/workflows/agent-attempt.yml). Code: [`task.py`](../scripts/pipeline/task.py),
[`agent_run.py`](../scripts/pipeline/agent_run.py), [`verify.sh`](../scripts/pipeline/verify.sh),
[`protected_paths.py`](../scripts/pipeline/protected_paths.py), [`evidence.py`](../scripts/pipeline/evidence.py).

The rule the design follows: **no job that builds or runs what the agent wrote holds a secret.**

| Job | Holds | Does not |
|---|---|---|
| Agent edits the code | the model credential, the frozen task | build, run or load anything the agent wrote; push or write to the repository |
| Check the agent's changes | nothing: no secrets, no environment, a read-only token | hold anything worth stealing; it is the only place the agent's code runs |
| Check the patch and open the pull request | a short-lived GitHub App token (contents and pull requests) | reach the model; build or run the patch; start an interpreter in the patched checkout |
| Record the outcome on the issue | permission to comment and label | anything else |

How a run goes:

1. **The task** is read from the Gate A snapshot and must be the snapshot approved in this run. It is
   placed after a fixed set of instructions, inside a tag with a random name that the text could not
   have predicted, so it cannot close its own fence.
2. **The agent edits files.** Read, search, edit and write, and nothing else: no shell or other
   code-running tool, no web access, no MCP servers. It runs in Claude Code's restricted mode, which
   confines the file tools to the checkout, does not load the repository's own settings or hooks, and
   refuses writes to settings and git files. Anything that would need a permission prompt is denied.
3. **Its work leaves that job as a patch file and a SHA-256.** Every later job uses the patch only if
   its hash is the one the agent job put out.
4. **A second job checks it.** It applies the patch to a clean checkout and refuses protected paths
   **before anything is built**. Then it regenerates the project, validates the What's New entries, builds
   and runs the unit tests, using the check script from a separate, untouched checkout.
5. **If the build or the tests fail, there is one more attempt**, with the budget that is left. It is a
   fresh run that starts from the first attempt's changes and gets what the checks reported, fenced as
   output to diagnose. A protected path, a patch that does not apply, or a check script that itself
   breaks is not retried.
6. **The publish job checks the patch against the protected paths again**, then pushes
   `agent/issue-<number>` (the name is built from the issue number, never read from a file) and opens
   the pull request. Ordinary code writes the body: the task and its snapshot hash, the agent's final
   message inside a code fence, the files, the checks, changed or removed test lines called out for the
   reviewer, and the run's attempts, turns, time and cost.
7. **If there is no pull request**, the issue gets a comment saying why, and the label `needs-human`.
8. **When the issue closes**, a small workflow (`tidy.yml`) takes off the labels that tracked its progress
   (`ready-for-gate`, `agent:go`, `agent:pr-open`, `needs-human` and the like). The labels that describe it stay.

**When the owner asks for changes.** Reviewing an agent pull request with "Request changes" (with the
review text or line comments saying what to change) sends it back to the agent. `revise.yml` freezes the
review as a hash-checked comment on the issue, labels the issue `agent:revise` and `agent:queued`, and starts
the agent workflow, which waits its turn in the queue. The agent starts from the version that was reviewed,
gets the frozen review fenced as data, and the same pull request is updated; CI and the review agent run
again. A change gets at most two revisions, then it is handed to a person. Reviews by anyone but the owner
do nothing.

**When main overtakes a pull request.** Several agent changes can wait for a merge at once. The usual
cause of a conflict between them is gone: every change used to add its entry at the top of one file,
`WhatsNew.json`, and now adds its own file in `Kount/Resources/WhatsNew/`. Two changes can still touch the
same code, and GitHub runs no checks on a conflicting pull request. Nobody resolves it by hand: on every push to main, `redo.yml`
finds the agent's conflicting pull requests and puts their issues back in the queue, and each run replaces
the branch and updates the same pull request from the new main. After three redos a change is handed to a
person.

**When a job never gets a machine.** GitHub sometimes cancels a macOS job after fifteen minutes in the queue
without running a step. `rerun.yml` runs such a run's failed jobs again, at most twice, so a change is not
handed to a person for a failure that tested nothing.

**The ledger and the numbers.** Every agent run that had its turn appends one line to `runs.jsonl` on the
`pipeline-data` branch: issue, start and end, attempts, whether the first attempt passed, the outcome as a
short code, the model cost, and what the model calls used (`usage`: uncached input tokens, cache reads and
writes, output tokens, model time, and what caching saved against the same tokens uncached; null for a run that
never reached the model, and on lines written before 3 December 2026). The line holds numbers, dates and codes only; the job that writes it holds
the App's token and never sees issue or pull request text. The live page's "What the agent has done"
section is built from it (`scripts/pipeline/metrics.py`): merged changes, acceptance and first-pass rate
with 95% intervals, spend including failed runs, median times, and every run without a pull request by
reason. `metrics.py` also works out what each merged pull request cost, its failed runs counted, and the
cache read share and saving over the runs that reported usage; the page does not show those yet. Every model call (plan, attempt, triage, review) reports the same usage
record (`scripts/pipeline/usage.py`) in its log; with a subscription token the dollars are the list-price
equivalent Claude Code reports, not an invoice.

**Features: from one issue to several tasks.** A feature is usually more than one change. The owner adds
`spec:go` to a feature issue: it is frozen like an approval, and the agent, with read and search tools only,
reads the code and the product docs and proposes up to six tasks in order, each small or medium, each with
what "done" means. The proposal is posted as a hash-checked comment; nothing is created. If the owner adds
`spec:approved`, ordinary code (no model) creates exactly those tasks as issues, linked as sub-issues of the
feature, and starts triage on each. From there each task is an ordinary issue: the agent works on it only
after the owner's own `agent:go` (`spec.yml`, `breakdown.py`).

**The weekly report.** Every Monday `weekly.yml` posts an issue (label `weekly-report`) for the last seven
days: agent runs, pull requests opened and merged, the first-attempt pass rate with its interval, the model
spend and how much of it went to runs without a pull request, the share of the prompt read from cache (over
the runs that recorded usage), what waits for review, every run without a pull request by reason, and one recommendation. It is
written by fixed rules from the ledger, not by a model, so it costs nothing and claims nothing the numbers do
not show. The recommendation is the first rule that applies: pipeline faults first, then review piling up,
then a low first-pass rate; with too few runs it says so.

Every comment the pipeline writes links to the [live status page](https://zbencz3.github.io/kountr/).

**Before and after pictures.** When the checks pass, the same secret-free job captures three screens
(event list, Settings, What's New) on the change and on `main`, with a fixed clock and status bar. Two
captures of an unchanged screen still differ by a few edge pixels (6 of 3 million, measured on the first
real run), so that job also counts the differing pixels, and a screen is called "changed" only when at
least one pixel in 50,000 differs. The publish job never decodes a picture: it reads those counts,
checks they are numbers, accepts only plain PNG files of a sane size,
stores them on a branch that holds nothing but pictures (`agent-screenshots`), and the pull request shows
them side by side with each screen marked "changed" or "same". Like the checks, they are the agent's own
report. Taking or storing pictures can fail without failing the run.

The agent cannot merge. Branch protection applies to everyone, and the GitHub App is not a bypass actor.

### What this does not protect against

- **The pre-PR checks and pictures are the agent's own report.** They run in a job that executes the agent's code, so
  a hostile change could fake their result. That is why the pull request says so, and why the required
  CI checks on the pull request and a person's review are the real gates. The same job can at worst
  cause a pull request to be opened for a change that then fails CI.
- **The model credential is still in the agent job.** The agent has no tool that could send it anywhere,
  but the protection is the tool list and restricted mode, not physics. Use an API key in its own
  workspace with a spend limit, so a leak has a ceiling.
- **Text cleaning is best effort.** The owner approves, and the agent receives, the cleaned text; some
  Markdown trick may still show a reader of the issue page something different. The approval snapshot
  shows exactly what the agent was given.
- **An issue edited between the owner reading it and clicking** is caught only if triage had read it
  (the text must match what triage read). An issue approved without triage is frozen as it was when the
  label event fired.

### The review agent (step 7)

Workflow: [`review.yml`](../.github/workflows/review.yml). Code: [`scripts/pipeline/review.py`](../scripts/pipeline/review.py).

CI can tell that a change builds and passes its tests. It cannot tell that the change is what was asked
for. On every pull request from an `agent/issue-<n>` branch, a second model reads the approved task and
the full diff and answers with a JSON object: does the change match the task, is there scope creep, was
a test weakened or a behaviour left untested, and up to eight findings.

| Job | Holds | Cannot |
|---|---|---|
| Read the change | the model key, the task, the diff | write anywhere; the model has no tools; nothing from the pull request is built or run |
| Post the review | permission to comment on the pull request | reach the model; approve or request changes |

- It runs only for the agent's branches in this repository. Pull requests from forks do not start it.
- The scripts come from the base branch, so a pull request cannot change the code that reviews it.
- The task and the diff are each fenced in a tag with a random name, so neither can close its own fence.
- The answer is checked against fixed lists; a finding may only name a file that is in the diff; the
  comment is written by code. A diff too long to read whole is not reviewed at all, and the comment
  says so, because a partial review that looks complete is worse than none.
- **It is advice.** The comment says so, shows what it cost, and states that its verdicts have not been
  calibrated against the owner's own reviews yet. It cannot approve, and merging stays with a person.

### Limits

| Limit | Value | Where |
|---|---|---|
| Spend per run, both attempts together | $1.00 (`AGENT_BUDGET_USD`) | `--max-budget-usd`; the second attempt gets what the first left |
| Attempts | 2 | `gate-a.yml` |
| Turns per attempt | 40 | `--max-turns` |
| Time | 22 minutes for the agent step, 20 for build and tests | workflow timeouts |
| Files changed | 30 | `protected_paths.py` |
| Agents running at once | 1 for the repository | the queue (`agent_queue.py`), with job concurrency behind it |

### Rehearsals (2026-12-01 and 02)

Two real runs on a developer machine, on throwaway copies, before anything ran on GitHub.

| Task | Result | Turns | Agent time | Cost (`claude-sonnet-5-5`) |
|---|---|---|---|---|
| Change the sentence under "No Events Yet" | right line changed, correct What's New entry (2 files) | 14 over 2 rounds | 29 s | $0.17 |
| Show the version and build at the bottom of What's New | new function, view change, test, What's New entry (4 files) | 12 | 20 s | $0.09 |

The first used an earlier design and cost a second round only because of a bug in the check script,
since fixed. The second used the design described above: restricted mode, edit-only, then the
secret-free check, which passed (107 unit tests). Restricted mode was also tested directly: a write
outside the checkout, to `.claude/settings.json` and to `.git/hooks` were each refused.

Two easy tasks are not a measurement. The eval phase does that.

## Stopping everything

The repository variable `AGENT_ENABLED` is the switch for every agent workflow. Anything other than
`true` and none of them start:

```bash
gh variable set AGENT_ENABLED --body false --repo zbencz3/kountr
```

Backups: disable a workflow under Actions, or revoke the model key in the Claude Console.

## One-time setup (owner only)

1. **A model key for triage only**, created in the Claude Console in its own workspace with a monthly
   spend limit. A separate key per workflow means a leak or a runaway in one cannot spend another's budget.
2. **An environment** named `agent-triage`, restricted to `main`, holding that key:

   ```bash
   gh secret set ANTHROPIC_API_KEY --env agent-triage --repo zbencz3/kountr
   ```

   The review agent needs the same in an environment named `agent-review`. Do not restrict that one to
   `main`: its workflow runs on the agent's pull request branches.

   For the agent's run, a second environment `agent-implement` (restricted to `main`) with its own
   credential. Recommended: `ANTHROPIC_API_KEY`, a second key in its own workspace with a spend limit, so
   that a leak has a ceiling. `CLAUDE_CODE_OAUTH_TOKEN` (from `claude setup-token`, billed to a Claude
   subscription) also works, but a leaked subscription token has no such limit.
3. **A GitHub App for the agent's pull requests.** A pull request opened with the workflow's own token
   does not start CI, so the publish job uses an App:
   - Settings → Developer settings → GitHub Apps → New GitHub App. Name it (for example
     `kountr-agent`), untick Webhook → Active.
   - Repository permissions: **Contents: Read and write**, **Pull requests: Read and write**. Nothing
     else; in particular not Workflows and not Administration.
   - "Only on this account", create, then **Generate a private key** (a `.pem` downloads) and
     **Install App** on the `kountr` repository only.
   - Store both in a third environment, `agent-publish`, restricted to `main`:

     ```bash
     gh secret set AGENT_APP_ID --env agent-publish --repo zbencz3/kountr
     ```

     ```bash
     gh secret set AGENT_APP_PRIVATE_KEY --env agent-publish --repo zbencz3/kountr < ~/Downloads/kountr-agent.private-key.pem
     ```

   - Do not add the App as a bypass actor on branch protection.

4. **The labels** in [`scripts/pipeline/labels.json`](../scripts/pipeline/labels.json).
5. **Switch it on:**

   ```bash
   gh variable set AGENT_ENABLED --body true --repo zbencz3/kountr
   ```

## Not verified yet

Nothing on this page has run on GitHub yet. The review agent has only been exercised against a fake
model server; its judgement on real pull requests is untested. For the agent's run, beyond the rehearsals above: installing
the agent on a hosted runner, environment secrets inside the reusable workflow, the artifact hand-over
between jobs, the App token, the push and the pull request call are untested, and the agent has only been
tried on two easy tasks.

For triage and Gate A, checked so far: the unit tests (cleaning, validation, the
decision rules, the snapshot round trip and tamper check), and the model call against a fake server with
the pinned client library (a normal answer, a refusal and an overloaded API). Open until the first real
issue: the real model's answers on real issues, the environment's key, and the label and comment calls.

The model client's own dependencies are not pinned by hash yet; that belongs to the safety-hardening phase.
