# RFC: Agent-made changes for a regulated mobile team

**Status:** proposed, reviewed by the author · **Date:** 2026-12-03 · **Reviewer:** Zsolt Bencze (self-review; outside
review welcome on the pull request) · **Evidence:** this repository and its [live page](https://zbencz3.github.io/kountr/)

## 1. Summary

Let a coding agent turn small, well-defined tickets into reviewed pull requests, inside a pipeline where
people approve at fixed gates and every step leaves a record. Start with one team and one ticket type,
measure, and widen only when the numbers say so. A two-day pilot on one app opened 4 pull requests, and all 4
were merged. It cost $1.05 in model usage in total, and every run that failed did so because of the
pipeline's own setup, not the agent's work. The pilot is small; the proposal is built to find out, cheaply
and safely, whether it holds up on a real team.

## 2. Problem

- **Small tickets wait.** Copy changes, small bugs and one-screen tweaks sit in the backlog because each
  one costs an engineer a context switch, a build and a review.
- **AI tools are already used, without controls.** Engineers paste code into chat tools and accept
  suggestions in the IDE. Nothing records what the model saw, what it changed or who approved it. In a
  regulated product that is a finding waiting to happen.
- **Change control needs evidence, not trust.** Auditors ask who approved a change, what was tested and
  how it reached users. Agent work must answer those questions at least as well as human work does.

## 3. Proposal

A ticket goes through fixed steps. People decide at the gates; the agent never decides alone.

1. **Triage** (a cheap model, no tools): labels type, size and risk. Code checks the labels against an
   allowed list.
2. **Gate A, a person:** the owner approves the ticket for the agent. The ticket is **frozen** at that
   moment (its text plus a hash), so later edits or comments cannot change the task.
3. **Agent run:** file tools only, no network, no secrets, a hard spending cap per run. A separate job with
   no secrets builds the change, runs the tests, takes screenshots and rejects edits to protected paths.
4. **Pull request with evidence:** what changed, the criteria and whether each passed, screenshots before
   and after, cost, and which product docs the agent actually read.
5. **Review agent**, then **a person merges.** A branch rule enforced by GitHub, not a convention, means
   the agent cannot merge its own work.
6. **Release:** a signed build goes to internal testers automatically; **Gate B, a person,** approves it
   for external testers.

Recovery is built in: changes overtaken by others are redone (at most 3 times), jobs that never got a
machine are rerun (at most 2), and "request changes" sends the agent back with the frozen review (at most 2
rounds, then a person).

## 4. Safety model

The governing rule is the **Rule of Two**: no job ever holds untrusted text (tickets, comments, pull
request content), secrets and a way to write or reach the network at the same time.

| Control a regulated team needs | How the pipeline provides it |
|---|---|
| Change approval, recorded | Gate A (frozen ticket, hashed), a required human approval to merge, Gate B before external users |
| Segregation of duties | The agent writes code; it cannot approve, merge, release or change settings. Its token has no workflow or admin rights |
| Traceability | Ticket → frozen snapshot hash → pull request with evidence → build number → `released` label; one ledger line per run |
| Protected areas | Paths for payments, entitlements, signing and CI fail the check job if the agent touches them; "must refuse" tasks are part of the evaluation |
| Data handling | The agent sees code and the frozen ticket only. Tickets must not carry personal data (the issue forms say so). Model provider terms and data retention are reviewed in stage 0 |
| Stop | One variable switches the agent off; every run has a budget cap; each gate also works without automation |

## 5. Evidence from the pilot

From the live ledger (one solo-run app, two days, so the intervals are wide on purpose):

| Measure | Result | 95% interval |
|---|---|---|
| Pull requests merged / opened | 4 / 4 | 51%–100% |
| Runs whose checks passed first time | 8 / 11 | 43%–90% |
| Model spend, total / per merged change | $1.05 / $0.26 | — |
| Ticket approved → pull request | 0.6 h (median) | — |
| Pull request → merge | 9.2 h (median) | — |
| Runs without a pull request | 5 of 14: 3 jobs never got a machine, 2 setup faults; none was the agent's work | — |

An offline evaluation replayed 6 real bugs from the app's history: **5 of 6 fixed (83%, 44%–97%)** for
$0.66, with no protected file touched. The miss matters more than the hits: the agent added a second Edit
button instead of fixing stacked sheets, and its test passed. CI would have been green. This is why a
person reviews every change, and why "tests pass" is not the acceptance criterion.

What the numbers say: the agent is fast and cheap; the waiting is on people (9 hours to merge against
36 minutes to produce), and the failures were in the plumbing. Both point at the rollout, not the model,
as the risk to manage.

## 6. Rollout plan

Each stage has exit criteria. Missing them means stop and fix, not push on.

| Stage | Scope | Exit criteria |
|---|---|---|
| **0. Readiness** (2 weeks) | One repository: tests and a coverage floor, a CLAUDE.md, product docs, protected paths agreed with QA and security, data-handling and vendor sign-off | Checklist complete; security and QA have signed the protected-path list |
| **1. Copy and config** (4 weeks) | One team, owner-approved copy and colour tickets only | ≥ 20 runs; acceptance ≥ 70% (lower bound reported); zero protected-path violations; reviewer minutes per pull request not above the team's baseline |
| **2. Small bugs** | Add size-S bugs; an eval set from the team's own history, the held-out half frozen before the first run | Held-out pass rate reported with its interval; rework (revision rounds) ≤ 1 per pull request on average; no escaped defect traced to an agent change |
| **3. Second team** | The same harness as a shared, reusable workflow; feature breakdown with approval per task | The second team reaches stage 1's criteria without changes to the safety model |

## 7. How success is measured

Reported weekly, always with intervals and with failures listed by name: acceptance rate, first-pass check
rate, revision rounds, time to pull request, time to merge, cost per merged change, escaped defects, and
reviewer minutes per pull request (sampled). The last two matter most to a regulated team and are the ones
the pilot could not measure.

## 8. Risks

| Risk | Mitigation |
|---|---|
| Plausible but wrong fixes pass review | Evidence must show the bug reproduced and fixed; reviewers grade against the criteria, not the tests; the eval tracks this failure type |
| Reviewers rubber-stamp | Sample reviews in retro; keep pull requests small (size S only until stage 3); measure reviewer minutes |
| Prompt injection through tickets | Frozen snapshot, Rule of Two, no network and no secrets in the agent job, protected paths |
| Personal data in tickets reaches the model provider | Issue forms forbid it; triage flags it; provider retention terms reviewed in stage 0 |
| Runner capacity (seen in the pilot) | Bounded reruns; macOS runners budgeted separately |
| Cost or terms change at the vendor | Spending caps per run and per month; the harness is plain CI and can call another model |
| Juniors lose learning work | Keep a share of small tickets for people; agent pull requests double as review practice |

## 9. Cost

Model usage in the pilot: about $0.26 per merged small change, with a hard cap of $1 per run and a monthly
budget. The larger cost is CI: the check job runs about 14 minutes on a macOS runner, most of it waiting for
a machine. The maintenance cost is the harness itself: about a dozen workflows and scripts with tests,
owned by one platform engineer at a fraction of their time.

## 10. Alternatives

- **An off-the-shelf action or a vendor's coding agent:** faster to start. Less control over what the agent
  sees, over the evidence on each pull request and over the gates, which is what an auditor asks about.
  Worth re-evaluating at stage 3, when the requirements are known from use rather than guessed.
- **IDE assistants only:** helpful for individuals, but no record and no gates; it leaves the problem in
  section 2 as it is.
- **Do nothing:** the backlog of small tickets stays, and so does uncontrolled use of chat tools.

## 11. Open questions for the reviewer

1. Which paths are protected for this product, beyond payments, entitlements, signing and CI?
2. Is a person's approval at Gate A enough, or does a second approver need to sign for higher-risk labels?
3. Which model providers are acceptable under the team's data agreements?
4. Who owns the harness after stage 3?

## 12. Decision requested

Approve stage 0 for one repository, with a named owner and a go or no-go review after stage 1.
