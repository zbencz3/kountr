# ADR 0005: One ledger line per agent run, on a data branch

Date: 2026-12-02. Status: accepted.

## Context

The pipeline has to answer "does it work?" with numbers: acceptance rate, first-pass check rate, cost per
merged change, time to pull request. GitHub keeps run logs and artifacts, but artifacts expire, and the
cost of a failed run is lost once a later run overwrites the issue comment.

## Options

1. **Derive everything from GitHub's history** when needed. No storage, but incomplete after artifacts
   expire, and slow.
2. **A ledger file on `main`.** Every run would need a pull request (the merge rule applies to the bot too).
3. **A ledger on a separate `pipeline-data` branch.** One JSON line per run, appended by a job that holds
   the App token for contents only and handles numbers, dates and fixed codes, never issue or pull request
   text.

## Decision

Option 3 (`ledger.py`). The live page and the weekly report build their numbers from it, with 95% Wilson
intervals (`metrics.py`). The first two days were backfilled from GitHub history.

## Consequences

- Unknown run results are accepted as words, not rejected: GitHub reports an undocumented `abandoned` for
  a cancelled called workflow, and the first strict version lost two runs to it.
- The ledger job is `continue-on-error`: a ledger failure never fails the agent's run.
- Small samples are shown as small: intervals, not bare percentages, and failures listed by reason.
