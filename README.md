# Kountr

An event counter for iOS, and the test bed for an **agentic release pipeline**: a GitHub issue becomes a
reviewed pull request and a TestFlight build, with a coding agent doing the engineering work inside a
safety model, and people deciding at two gates.

The app is small on purpose. The interesting part is the pipeline around it: what the agent may touch,
where a person must approve, how each run is verified, and how the whole thing is measured.

> **Status (2026-12-03):** the loop runs for real. Four issues have gone through it on GitHub: triage, the
> owner's approval, the coding agent, a secret-free build and test of its change, a pull request with
> evidence, the review agent, the owner's merge; all four were merged. Build 26120201 carried two of
> them to TestFlight's internal testers. Every run, and every reason a run ended without a pull request, is on
> the [live page](https://zbencz3.github.io/kountr/). Gate B is armed (an external tester group exists) and
> runs for the first time at the next release. How each step works, and what happens when one fails, is in
> [docs/agent-loop.md](docs/agent-loop.md).

## The pipeline

```mermaid
flowchart LR
    I[1 Intake<br/>issue form] --> T[2 Triage<br/>labels and risk]
    T --> GA{{Gate A<br/>owner approves}}
    GA --> P[3 Plan]
    P --> M[4 Implement<br/>agent in a sandbox]
    M --> V[5 Self-verify<br/>build and tests]
    V -- fails --> M
    V --> PR[6 Pull request<br/>with evidence]
    PR --> CI[7 CI and<br/>review agent]
    CI --> H{{Human review<br/>and merge}}
    H --> R[8 Release<br/>TestFlight internal]
    R --> GB{{Gate B<br/>owner approves}}
    GB --> X[9 External testers]
    X --> S[10 Tester signals]
    S -.-> I

    classDef built fill:#0d2b12,stroke:#34C759,color:#eaffea
    classDef planned fill:#161616,stroke:#555,color:#bbb,stroke-dasharray:4 3
    classDef written fill:#0d2b12,stroke:#34C759,color:#eaffea,stroke-dasharray:4 3
    classDef gate fill:#2b2500,stroke:#FFD60A,color:#fff7cc
    class I,T,M,V,PR,CI,R built
    class P,X written
    class S planned
    class GA,H,GB gate
```

Green is built, dashed green is written but has not run yet, dashed grey is planned, yellow is a decision
only a person can make.

**Live version:** [zbencz3.github.io/kountr](https://zbencz3.github.io/kountr/) shows the same pipeline as
a canvas, with what each step is doing right now. It is a static page ([`site/`](site)) that reads a
status file which a workflow refreshes whenever the pipeline moves.

| Step | What happens | Status |
|---|---|---|
| 1 Intake | Issues come in through [forms](.github/ISSUE_TEMPLATE) for bugs, features, chores and text or colour changes | built |
| 2 Triage | A model labels the issue and scores its risk. It has no tools and cannot write. See [the agent loop](docs/agent-loop.md) | built |
| Gate A | Only the owner's approval starts work, and it freezes the task so later edits cannot change it. Approved issues wait in a queue, one agent at a time | built |
| 3 Plan | For medium and large issues, the agent reads the code and posts a short plan on the issue before code is written | written, rehearsed locally; no medium or large issue yet |
| 4–6 Implement, verify, PR | A coding agent with file tools only edits the code inside spend, time and attempt limits; a separate job with no secrets builds and tests its patch; the patch is checked against the protected paths, and ordinary code opens the PR with evidence and before/after screenshots | built |
| 7 CI and review | Build, tests, coverage gate and secret scan on every PR, and the protected-path check on the agent's PRs; a second model compares the agent's change with the approved task and can only comment | built |
| Human review | A person merges. The agent cannot | always |
| 8 Release | A separate job with its own credentials builds, signs and uploads to TestFlight. See [the release train](docs/release.md) | built |
| Gate B | The owner tries the build, then approves the external step in GitHub, or from an [n8n form](docs/n8n-gates.md) | armed, first run at the next release |
| 9 External testers | The approved build goes to the external TestFlight group (the first build is in Apple's beta review) | armed |
| 10 Tester signals | Crashes and feedback become new issues | planned |

## Results so far

Small numbers, shown as small: every rate comes with its 95% interval, and failures are listed by name.

**Live, on real issues** (14 agent runs, 2–3 December 2026; from the [run ledger](docs/adr/0005-run-ledger-on-a-data-branch.md)):

| Measure | Result | 95% interval |
|---|---|---|
| Agent pull requests merged / opened | 4 / 4 | 51%–100% |
| Runs whose checks passed first time | 8 / 11 | 43%–90% |
| Model spend, total / per merged change | $1.05 / $0.26 | |
| Median time, approval → pull request / pull request → merge | 0.6 h / 9.2 h | |

The five runs without a pull request: three check jobs never got a macOS machine, two setup faults (a missing
credential, a publish step). None was the agent's work.

**Offline evaluation** ([how](docs/adr/0009-how-the-agent-is-evaluated.md)): six real bugs replayed from the
app's history, graded by a person: **5 of 6 fixed** (83%, 44%–97%), $0.66, no protected file touched. Failed:
`5537d45` ("Edit does nothing"), where the agent added a second Edit button and left the cause (stacked
sheets) in place, with a passing test. That is the case for a person reviewing every change. A larger set
with automatic checks and a frozen held-out half is written and verified, not yet run.

## Design records

- [docs/adr/](docs/adr/README.md): the decisions that shape the pipeline, one page each.
- [docs/safety-model.md](docs/safety-model.md): who holds what, what the agent may never touch, where a person decides.
- [docs/build-vs-buy.md](docs/build-vs-buy.md): this harness against a ready-made action and hosted coding agents.
- [docs/n8n-gates.md](docs/n8n-gates.md): deciding the gates from a local, model-free n8n.

## The app

Create named events, tap to count them, see the history as charts.

- SwiftUI, SwiftData with CloudKit sync, Swift 6
- Home-screen and lock-screen widgets with an interactive +1 button
- Live Activities, Shortcuts, Face ID lock, CSV import and export
- A one-time Pro purchase, verified by StoreKit

## Working on it

Requirements: Xcode 27.2 (what CI uses; Xcode 26 also builds it) and [XcodeGen](https://github.com/yonaskolb/XcodeGen).
The Xcode project is not committed: generate it first, and again after each pull.

```bash
xcodegen generate
```

```bash
xcodebuild test -project Kount.xcodeproj -scheme Kount -destination "platform=iOS Simulator,name=iPhone 17" -only-testing:KountTests
```

[CLAUDE.md](CLAUDE.md) has the full command list and the rules that both people and coding agents follow
here, including the protected areas an agent may not change.

## What CI checks

Every pull request runs [`.github/workflows/ci.yml`](.github/workflows/ci.yml):

- **Build and unit tests** on a pinned Xcode and simulator.
- **Coverage gate** on the logic layer (everything outside the SwiftUI views and the app entry point). The floor is committed in
  [`scripts/coverage-floor.json`](scripts/coverage-floor.json) and may only go up.
- **Generated project check:** the committed Xcode project must match `project.yml`.
- **Secret scan** of the full git history with gitleaks.
- **Pinned actions:** every GitHub Action is pinned to a commit SHA.

The workflow uses no secrets and has read-only permissions.

## How a release works

[`.github/workflows/release.yml`](.github/workflows/release.yml) turns a commit on `main` into a TestFlight
build: it picks the build number, signs with credentials that only that job can read, uploads once, tags
the commit, sets the tester notes from the merged pull request titles, and waits for the owner's approval
before external testers get the build. A failed step stops the run and opens an issue; nothing is retried.
[docs/release.md](docs/release.md) has the details and the one-time setup.

## Running it

[docs/operating.md](docs/operating.md) is the one-page guide: how to start a change, approve it, switch the
agent on and off, release, and see what the pipeline is doing.
[docs/features.md](docs/features.md) walks through building a feature: the breakdown into tasks, approving
them, the order they run in, and how the feature closes itself.

## Reporting a problem or asking for a change

Open an issue with one of the [forms](../../issues/new/choose). The "Text or colour change" form needs no
technical knowledge.

## License

Two licenses, on purpose:

- **The app** (`Kount/`, `KountWidget/`, `Shared/`, the tests, the Xcode project and all assets) is
  **all rights reserved**. You are welcome to read it; you may not reuse it or publish an app built from it.
  See [LICENSE](LICENSE).
- **The pipeline** (`.github/`, `scripts/`, `docs/`, `site/`) is **MIT**. Take the workflows and scripts and use them.
  See the `LICENSE` file in each of those directories.
