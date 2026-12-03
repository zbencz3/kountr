# Architecture decision records

One page per decision that shapes the pipeline: the context, the options, what was chosen and what it costs.
Written from the project's decision log; newer records may supersede parts of older ones and say so.

| # | Decision |
|---|---|
| [0001](0001-release-signing.md) | Manual signing for the release workflow |
| [0002](0002-edit-and-check-in-separate-jobs.md) | The agent edits in one job; its code runs in another, with no secrets |
| [0003](0003-the-agent-never-pushes.md) | The agent never pushes; its work leaves as a checked patch |
| [0004](0004-frozen-task-at-approval.md) | The task is frozen, with a hash, when the owner approves it |
| [0005](0005-run-ledger-on-a-data-branch.md) | One ledger line per agent run, on a data branch |
| [0006](0006-generated-xcode-project.md) | The Xcode project is generated, not committed |
| [0007](0007-gates-in-n8n.md) | The gates can be decided from a local, model-free n8n |
| [0008](0008-merge-rule-enforced-by-github.md) | "The agent cannot merge" is a GitHub rule, not a habit |
| [0009](0009-how-the-agent-is-evaluated.md) | How the agent is evaluated |
