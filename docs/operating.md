# Operating the pipeline

The short version of how to run it, stop it and see what it is doing. The reasoning behind each step is
in [agent-loop.md](agent-loop.md) and [release.md](release.md).

Which label to add when, and who can start what: the [label cheatsheet](labels.md).

## Start a change

1. **Open an issue with a form:** [New issue](https://github.com/zbencz3/kountr/issues/new/choose). The
   "Text or colour change" form needs no technical knowledge.
2. **Wait for triage** (about a minute). It labels the issue and comments with one of three outcomes:
   - `ready-for-gate`: clear enough to start.
   - `needs-info`: it asks up to two questions. Answer by editing the issue, then run triage again (below).
   - `needs-human`: a protected area or a high risk. Not for the agent.
3. **Approve it:** add the label `agent:go` to the issue. Only the owner's label counts. This freezes the
   task; later edits do not change it.
4. **The agent works.** For medium and large issues it posts a plan first. Then it edits, the checks run,
   and a pull request appears on the branch `agent/issue-<number>` with the evidence and before/after
   screenshots. A second model comments on it. If there is no pull request, the issue gets a comment
   saying why.
5. **Review and merge** the pull request like any other. Use "Create a merge commit".
   **Not quite right?** Review it with "Request changes" and say what to change, in the review text or as
   line comments. The agent revises the same pull request (at most twice; then it is yours). Comments
   without "Request changes" are not sent to the agent.
6. **Release:** Actions → Release → Run workflow, on `main`. The build reaches internal TestFlight testers
   in about six minutes.

Gates A and B (steps 3 and the external release) can also be decided from n8n: a push when a gate waits,
and a form to approve or reject. Optional; see [n8n-gates.md](n8n-gates.md).

## The board

The GitHub Projects board **Kountr pipeline** (on the owner's profile) shows every issue in a column:
Inbox, Triage, Needs approval, Queued, Agent working, In review, Merged, Released. The labels stay the
source of truth; `board.yml` places every open and recently closed issue after each pipeline workflow and
hourly. It needs a classic personal token with only the `project` scope, stored as `PROJECT_TOKEN` in the
`board` environment; without it the board is simply not updated. (Fine-grained tokens cannot reach a project
owned by a personal account; `project` gives no access to any repository.)

## Start a bigger feature

The full walk-through, with tips and what to do when something goes wrong: [features.md](features.md).

1. Open it with the **Feature request** form and wait for triage.
2. Add the label **`spec:go`**. A few minutes later the issue has a comment with up to six proposed tasks,
   in order. Nothing is created yet.
3. Happy with it: add **`spec:approved`**. The tasks become issues, linked under the feature, and triage
   reads each. Not happy: edit the feature, remove `spec:go` and add it again.
4. Approve the tasks one by one, in order, with `agent:go`, as for any issue. They run one at a time in the
   order approved, so each builds on the one merged before it.
5. When the last task is closed as done, the feature closes itself with a comment (`tidy.yml`). A task
   closed as "not planned" leaves the feature open for you to decide. If a task could not be linked under
   the feature, the "Tasks created" comment says which, with GitHub's answer.

To see a feature with its tasks on the board, add a view grouped by **Parent issue**: each feature becomes a
group holding its tasks, next to the Status lanes.

## Turn the agent on and off

Off (stops triage and the agent at once; CI and releases keep working):

```bash
gh variable set AGENT_ENABLED --body false --repo zbencz3/kountr
```

On:

```bash
gh variable set AGENT_ENABLED --body true --repo zbencz3/kountr
```

Check:

```bash
gh variable get AGENT_ENABLED --repo zbencz3/kountr
```

## See what it is doing

- **The live canvas:** [zbencz3.github.io/kountr](https://zbencz3.github.io/kountr/). Each step shows
  whether it is running, waiting for the owner, passed or failed.
- **The runs:** [Actions](https://github.com/zbencz3/kountr/actions). "Triage", "Gate A and agent run",
  "Review agent", "Release".
- **The issue itself:** triage's comment, the approval snapshot, the plan and the outcome are all there.

## Run a step again

Triage an issue again (after it was edited):

```bash
gh workflow run triage.yml --repo zbencz3/kountr -f issue=<number>
```

Run the agent again on an issue that is already approved (same frozen task):

```bash
gh workflow run gate-a.yml --repo zbencz3/kountr -f issue=<number>
```

The issue joins the queue of approved issues (label `agent:queued`) and runs when it reaches the front. The
same command restarts a queue that stands still: use the number of the queued issue that was approved first.

To change the task instead: remove `agent:go`, edit the issue, run triage again, then add `agent:go` again.

## Release by hand

```bash
gh workflow run release.yml --repo zbencz3/kountr --ref main
```

To release on every merge instead:

```bash
gh variable set RELEASE_ON_MERGE --body true --repo zbencz3/kountr
```

To offer builds to external testers after the owner's approval, name the TestFlight group:

```bash
gh variable set EXTERNAL_TESTER_GROUP --body "External Testers" --repo zbencz3/kountr
```

## Limits and spend

| What | Value | Change it with |
|---|---|---|
| Spend per agent run (plan and both attempts) | $1.00 | `gh variable set AGENT_BUDGET_USD --body 1.00 --repo zbencz3/kountr` |
| Model for the agent | `claude-sonnet-5-5` | `gh variable set AGENT_MODEL --body <model> --repo zbencz3/kountr` |
| Monthly ceiling | the spend limit on the API key's workspace | the Claude Console |

Each triage comment, pull request and review comment shows what that step cost.

## If something goes wrong

- **Stop everything:** set `AGENT_ENABLED` to `false` (above).
- **A run is misbehaving:** Actions → open the run → Cancel run.
- **A key may have leaked:** revoke it in the Claude Console (model key) or regenerate the private key on the
  GitHub App's page, then store the new one with the setup steps in [agent-loop.md](agent-loop.md).
- **A release stopped:** it opens an issue naming the failed step; see "When a release stops" in
  [release.md](release.md).
