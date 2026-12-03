# Building a feature with the pipeline

A single small change (a wording, a colour, one bug) goes straight through as one issue. A **feature** is
bigger: several changes that belong together. The pipeline breaks it into small tasks, you approve the plan
and then each task, the agent builds them one after another, and the feature closes itself when the last
one is done. This page is the whole procedure, start to finish.

## When to use it

| You want | Use |
|---|---|
| A wording or colour change | The **Text or colour change** form; one issue |
| A bug fixed | The **Bug report** form; one issue |
| Something new that touches one screen and is clearly small | The **Feature request** form, then approve it directly with `agent:go` |
| Something new with several parts, or across screens | The **Feature request** form, then the breakdown below |

If you are unsure, use the breakdown: if the feature is small, it proposes a single task.

## Step by step

1. **Open the feature** with the [Feature request](https://github.com/zbencz3/kountr/issues/new?template=feature.yml)
   form. Say what you want to be able to do and why, list how you will know it is done (things a person can
   check in the app), say what is left out, and whether it is free or Pro. Triage labels it in about a minute.

2. **Ask for a breakdown:** add the label **`spec:go`**. A read-only agent reads the feature, the code and
   the product docs, and a few minutes later posts a comment with **up to six tasks, in order**. Each has a
   title, a size (S or M; a larger task means the feature should be split), what must be true when it is
   done, and which earlier task it depends on. Anything touching a protected area (purchases, sync, the app
   lock, signing) is flagged for you. Nothing is created yet. The comment carries a hash, so the tasks you
   approve are exactly the ones you read.

3. **Decide on the plan.**
   - Happy with it: add **`spec:approved`**. The tasks are created as issues, exactly as proposed, linked as
     **sub-issues of the feature**, and triage reads each one. A "Tasks created" comment lists them; if one
     could not be linked under the feature, it says which, with GitHub's answer.
   - Not happy: edit the feature's text, remove `spec:go` and add it again for a new proposal.

4. **Approve the tasks, in order.** Add **`agent:go`** to the first task (or decide it from the
   [n8n form](n8n-gates.md)). Approved tasks wait in the queue and the agent takes them **one at a time, in
   the order you approved them**. The next task starts as soon as the previous one has opened its pull
   request, from `main` as it is then. **If a task builds on the previous one, merge that pull request before
   approving the next task.** A pull request overtaken by another merge is redone automatically (at most
   three times).

5. **Review each pull request** as usual: merge it, or "Request changes" to send it back (at most two
   rounds). Merging a task's pull request closes that task.

6. **The feature closes itself** when every task under it is closed as done, with a comment. A task you
   close as "not planned" keeps the feature open, so you decide what happens to it.

7. **Release** when you want testers to have it: Actions → Release → Run workflow on `main`. The released
   tasks get the `released` label and move to **Released** on the board.

## Seeing it

- **On the feature itself:** GitHub shows its sub-issues with a progress bar.
- **On the board** ([Kountr pipeline](https://github.com/users/zbencz3/projects/1)): each task moves through
  Triage → Needs approval → Queued → Agent working → In review → Merged → Released. For a view per feature,
  add a view and set **Group by: Parent issue**; each feature becomes a group holding its tasks.
- **On the [live page](https://zbencz3.github.io/kountr/):** what is in flight and what is queued, right now.

## Writing a feature the breakdown can work with

- **One outcome, from the user's side.** "I want to sort my events by most recent" beats "add a sort menu".
- **Checkable criteria.** "The list is ordered by the latest tap, newest first" can be checked; "sorting
  feels natural" cannot.
- **Say what is out.** "No custom sort orders" keeps the tasks small.
- **Free or Pro, always.** Pro and purchases are a protected area; the agent will not change them without
  you.
- **Small on purpose.** If the proposal has six M tasks, the feature is probably two features.

## What it costs and how long it takes

- The breakdown: a few cents, a few minutes.
- Each task: what any agent run costs (in the pilot about $0.26 per merged change, capped at $1 per run),
  about half an hour from approval to pull request, most of it waiting for a macOS machine.
- Your time: reading one proposal, one approval per task, one review per pull request.

## When something goes wrong

| What you see | What to do |
|---|---|
| The breakdown comment says it failed | It says why. Edit the feature if needed, remove and re-add `spec:go` |
| A task was created but not linked under the feature | Link it by hand from the feature (Create sub-issue → Add existing); the "Tasks created" comment names it |
| A task got `needs-human` | It touches a protected area. Do it yourself, or change the task and approve it knowing why |
| The queue stands still | `gh workflow run gate-a.yml --repo zbencz3/kountr -f issue=<the first approved task>` |
| You want to stop everything | `gh variable set AGENT_ENABLED --body false --repo zbencz3/kountr` |

How the breakdown itself is built and kept safe (a read-only model, a frozen proposal, issues created by
plain code) is in [agent-loop.md](agent-loop.md).
