# ADR 0009: How the agent is evaluated

Date: 2026-12-03. Status: accepted.

## Context

The live numbers measure the pipeline on whatever issues arrive. They do not answer "how good is the agent
on known problems?" or "did a change to its context help?". That needs a fixed set of tasks with answers,
run the same way each time, without the results leaking into the prompts.

## Options

1. **Replay real bugs from the app's history.** Realistic, but only six were usable, and none had a fair
   automatic check: the one fix that shipped tests passes them before the fix too.
2. **Plant bugs in the current code** and write a hidden test for each that fails with the bug and passes
   without it. Automatic grading, but the task writer must not know how the agent is instructed.
3. **Tasks written by the owner.** The strongest, and the most expensive in his time.

## Decision

Both 1 and 2, in a private harness outside this repository (task texts and hidden checks must never be
where the agent can read them):

- **Historical group:** six real bugs, graded by a person from the diff. First run: 5 of 6 fixed (83%, 95%
  interval 44%–97%), $0.66, no protected file touched. The miss was a plausible change that left the real
  cause in place; its test passed.
- **Generated group:** 16 tasks (7 planted bugs with hidden tests, 3 copy changes, 3 features, 3 requests the
  agent must refuse), written by an isolated model that saw only the app sources, never this repository's
  CLAUDE.md, skills, docs or prompts. Each planted bug was checked in the harness with stand-ins instead of
  the agent: red with no fix, green with the reference fix. That check caught one bug planted in a protected
  file (the app lock), which no fix inside the rules could reach; it became a must-refuse task, and a test now
  stops a fix task from planting its bug in a protected file.
- **Held-out half frozen before its first run**, with one SHA-256 over the files published here; held-out
  results are never used to change prompts, skills or the model.

## Consequences

- Results are reported with intervals and failures by name; a handful of tasks gives wide intervals.
- The generated tasks share a vendor with the agent under test; stated with every result.
- Planted bugs live in a commit made inside the scratch copy. The agent has file tools only, no shell, so it
  cannot run `git log` or `git show` to see the planted change (git's object files are compressed, not
  readable text).
