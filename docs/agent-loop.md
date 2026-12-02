# The agent loop

How an issue becomes work for the coding agent, and what stops an issue from steering the pipeline.
This page grows as the steps land. Built so far: **triage** and **Gate A**.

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
- **Only the pipeline's own comment will be trusted.** The steps that read the snapshot are not built yet.
  They will accept one only if the Actions bot wrote it and its hash matches; the hash check and the
  "written by the bot" lookup already exist and are tested.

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

3. **The labels** in [`scripts/pipeline/labels.json`](../scripts/pipeline/labels.json).
4. **Switch it on:**

   ```bash
   gh variable set AGENT_ENABLED --body true --repo zbencz3/kountr
   ```

## Not verified yet

Triage and Gate A have not run on GitHub. Checked so far: the unit tests (cleaning, validation, the
decision rules, the snapshot round trip and tamper check), and the model call against a fake server with
the pinned client library (a normal answer, a refusal and an overloaded API). Open until the first real
issue: the real model's answers on real issues, the environment's key, and the label and comment calls.

The model client's own dependencies are not pinned by hash yet; that belongs to the safety-hardening phase.
