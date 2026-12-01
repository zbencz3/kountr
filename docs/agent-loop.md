# The agent loop

How an issue becomes work for the coding agent, and what stops an issue from steering the pipeline.
This page grows as the steps land. Built so far: **triage**, **Gate A**, and the **coding agent's run**
(implement, self-verify and the pull request with its evidence), and the **review agent**. A plan posted
before the code is written is not built yet.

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
  blocks, invisible and direction-changing characters and control sequences are removed. What a reader
  of the issue page cannot see, the model does not see.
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
  SHA-256. Every later step reads the task from that comment and checks the hash; it never reads the live
  issue or its other comments. Editing the issue after approval changes nothing. To change the task:
  remove `agent:go`, edit, approve again.
- **Only the pipeline's own comment is trusted.** The agent's task is read from the newest snapshot that
  the Actions bot wrote and whose hash still matches. A comment by someone else that imitates one is
  ignored.

## The agent's run (steps 4 to 6)

Same workflow, three more jobs. Code: [`task.py`](../scripts/pipeline/task.py),
[`agent_run.py`](../scripts/pipeline/agent_run.py), [`verify.sh`](../scripts/pipeline/verify.sh),
[`protected_paths.py`](../scripts/pipeline/protected_paths.py), [`evidence.py`](../scripts/pipeline/evidence.py).

| Job | Holds | Cannot |
|---|---|---|
| Agent implements the task | the model credential, the frozen task | push or write to the repository (read-only token); run commands or reach the web (the agent has file tools only) |
| Check the patch and open the pull request | a short-lived GitHub App token that can push a branch and open a pull request | reach the model; it never executes the patch |
| Record the outcome on the issue | permission to comment and label | anything else |

How a run goes:

1. **The task** is built from the Gate A snapshot and placed after a fixed set of instructions, fenced
   off as data.
2. **The agent edits files.** Its toolbox is read, search, edit and write. It has no shell, no web access
   and no MCP servers, and prompts for anything else are denied. It reads `CLAUDE.md` and the
   [`kountr-change`](../.claude/skills/kountr-change/SKILL.md) skill.
3. **The checks run** ([`verify.sh`](../scripts/pipeline/verify.sh)): regenerate the project, validate the
   What's New file, build, run the unit tests. They execute code the agent wrote, so they run in a child
   process with the model credentials removed from its environment.
4. **Failures go back to the agent**, in the same session, with a short description of what failed. At
   most three rounds, inside one budget for the whole run (default $1.00). If the check script itself
   breaks, the run stops at once; the agent is not asked to fix the pipeline.
5. **The work leaves as a patch file.** A second job applies it to a clean checkout and checks every
   changed path against the protected list **before anything is pushed**. The scripts that judge the
   patch come from a separate, untouched checkout, so a patch cannot change the code that checks it.
6. **A pull request is opened by ordinary code**, not by the model, on the branch `agent/issue-<number>`.
   Its body is the evidence: the task and its snapshot hash, the agent's final message quoted as plain
   text, the files, the checks that ran, edits to existing tests called out for the reviewer, and the
   run's model, turns, time and cost. CI then runs on it like on any pull request, plus the
   protected-path check again.
7. **If there is no pull request**, the issue gets a comment saying why, with the failed check and the
   agent's last message, and the label `needs-human`. Nothing is pushed.

The agent cannot merge. Branch protection applies to everyone, and the GitHub App is not a bypass actor.

### The review agent (step 7)

Workflow: [`review.yml`](../.github/workflows/review.yml). Code: [`scripts/pipeline/review.py`](../scripts/pipeline/review.py).

CI can tell that a change builds and passes its tests. It cannot tell that the change is what was asked
for. On every pull request from an `agent/issue-<n>` branch, a second model reads the approved task and
the full diff and answers with a JSON object: does the change match the task, is there scope creep, was
a test weakened or a behaviour left untested, and up to eight findings.

| Job | Holds | Cannot |
|---|---|---|
| Read the change | the model key, the task, the diff | write anywhere; the model has no tools |
| Post the review | permission to comment on the pull request | reach the model; approve or request changes |

- It runs only for the agent's branches in this repository. Pull requests from forks do not start it.
- The scripts come from the base branch, so a pull request cannot change the code that reviews it.
- The answer is checked against fixed lists; a finding may only name a file that is in the diff; the
  comment is written by code. A diff too long to read whole is not reviewed at all, and the comment
  says so, because a partial review that looks complete is worse than none.
- **It is advice.** The comment says so, shows what it cost, and states that its verdicts have not been
  calibrated against the owner's own reviews yet. It cannot approve, and merging stays with a person.

### Limits

| Limit | Value | Where |
|---|---|---|
| Spend per run, all rounds | $1.00 (`AGENT_BUDGET_USD`) | `--max-budget-usd`, tracked across rounds |
| Rounds | 3 | `agent_run.py` |
| Turns per round | 40 | `--max-turns` |
| Time | 35 minutes for the agent step, 45 for the job | workflow timeouts |
| Files changed | 30 | `protected_paths.py` |
| Runs at once | 1 for the repository | workflow concurrency |

### Rehearsal (2026-12-01)

The run was rehearsed once on a developer machine, on a throwaway clone, with a text-change task
("change the sentence under 'No Events Yet'"): the agent changed the right line and added a correct What's
New entry in two files, in 14 turns and 29 seconds, for $0.17 on `claude-sonnet-5-5`. The first rehearsal
also found a bug in the check script (fixed, with a test for how the runner reports it). The agent's
changes then passed the real build and all 106 unit tests, applied cleanly as a patch, passed the
protected-path check, and produced the pull request text. One run is not a measurement; the eval phase
does that.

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
   credential: either `ANTHROPIC_API_KEY` (a second key with its own spend limit) or
   `CLAUDE_CODE_OAUTH_TOKEN` (from `claude setup-token`, billed to a Claude subscription).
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
model server; its judgement on real pull requests is untested. For the agent's run, beyond the rehearsal above: installing
the agent on a hosted runner, the App token, the push and the pull request call are untested, and the
agent has only been tried on one easy task.

For triage and Gate A, checked so far: the unit tests (cleaning, validation, the
decision rules, the snapshot round trip and tamper check), and the model call against a fake server with
the pinned client library (a normal answer, a refusal and an overloaded API). Open until the first real
issue: the real model's answers on real issues, the environment's key, and the label and comment calls.

The model client's own dependencies are not pinned by hash yet; that belongs to the safety-hardening phase.
