# ADR 0003: The agent never pushes; its work leaves as a checked patch

Date: 2026-12-01. Status: accepted.

## Context

A pull request must start CI, and pushes made with the workflow's own `GITHUB_TOKEN` do not. So something
needs a GitHub App token with write access to contents and pull requests. The spec had the agent itself
authenticate as the App.

## Options

1. **The agent job holds the App token** and pushes its branch. One job, but the token sits next to the
   model and the issue text.
2. **A separate publish job** applies the agent's patch to a clean checkout, runs the protected-path check
   from a second, untouched checkout, then pushes `agent/issue-<number>` and opens the pull request.

## Decision

Option 2. The App token never enters a job that runs the model. The patch travels between jobs with a hash
chain, the branch name comes from the issue number only, and the protected-path check reads git's
NUL-separated output (quoted names once bypassed it), case-insensitively, including symlinks and nested
rule files.

## Consequences

- One more job and an artifact per run.
- The App can write to contents and pull requests but has no `workflows` permission and is not a bypass
  actor, so it can neither change CI nor merge ([ADR 0008](0008-merge-rule-enforced-by-github.md)).
- The App token appears in a git remote URL inside the publish job's temporary repository (the standard
  form); the runner is discarded afterwards.
