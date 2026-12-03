# Build, buy or pass: this harness against the alternatives

Written 2026-12-03, from public documentation as understood on that date. Vendors change these products
often; check their current docs before relying on a detail here.

## The question

A team that wants agents to turn issues into pull requests has three broad choices:

1. **Build** a harness like this one: GitHub Actions workflows that call a coding agent (Claude Code here)
   inside a safety model the team designs.
2. **Adopt a ready-made action**, such as Anthropic's Claude Code GitHub Action: the agent runs in a
   workflow, started by a mention or an issue event, with configuration for tools and permissions.
3. **Buy a hosted coding agent** from a platform or tracker vendor (for example GitHub's Copilot coding
   agent, or agents wired into an issue tracker): assign an issue, get a draft pull request.

## What each gives you

| | Build (this harness) | Ready-made action | Hosted vendor agent |
|---|---|---|---|
| Time to a first pull request | Days to weeks | Hours | Minutes |
| Where the agent runs | Your CI, your split of jobs | Your CI, usually one job | The vendor's environment |
| Who holds the model credential and the write token | Separate jobs; never together (ADRs [0002](adr/0002-edit-and-check-in-separate-jobs.md), [0003](adr/0003-the-agent-never-pushes.md)) | Usually the same job | The vendor |
| Approval before work starts | Gate A with a frozen, hashed task ([0004](adr/0004-frozen-task-at-approval.md)) | A mention or label; the live issue text | Assigning the issue |
| Evidence on the pull request | Criteria, before/after screenshots, cost, docs read | What the action posts | What the vendor posts |
| Protected paths | Checked outside the agent, fail the run | Configurable through tool rules | Vendor settings |
| Metrics | A ledger per run, intervals on the live page ([0005](adr/0005-run-ledger-on-a-data-branch.md)) | Build your own | Vendor dashboards |
| Model choice | Any Claude model per step; others possible | Claude | The vendor's |
| Maintenance | About a dozen workflows and scripts with ~450 tests; one owner | Updates from upstream | None |
| Cost | Model use (about $0.26 per merged change in the pilot) plus CI minutes | The same model use plus CI | A per-seat or usage price |

## When to choose which

- **Pass** when small tickets are rare, the codebase has no tests to check an agent's work against, or the
  team has no one to review agent pull requests. An agent multiplies review work before it saves any.
- **Buy** when speed to value matters most, the code and tickets may go to the vendor under the team's data
  agreements, and the vendor's controls meet the team's change-control needs.
- **Adopt the action** when the team wants the agent inside its own CI and accounts, and is comfortable
  with the action's job shape, adding its own checks around it.
- **Build** when the team must prove, to itself or to an auditor, exactly what the agent saw, what it could
  touch, who approved what, and how well it works, and is willing to own the harness.

## For this project

Kountr built, on purpose: the point was to design and measure the safety model, not to get pull requests
fastest. For a real team the [rollout RFC](https://github.com/zbencz3/kountr/pull/71) recommends starting with the harness for one
team, and reviewing "buy" again at its third stage, once the requirements are known from use rather than
guessed. A harness built this way is also the measuring stick for that review: the same eval tasks can be
run through a vendor's agent and compared.
