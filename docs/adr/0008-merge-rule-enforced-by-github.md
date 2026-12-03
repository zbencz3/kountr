# ADR 0008: "The agent cannot merge" is a GitHub rule, not a habit

Date: 2026-12-03. Status: accepted.

## Context

`main` required the checks but no approval. The agent's App has `contents: write` and
`pull-requests: write`, so a token for it could have merged its own pull request once the checks were
green. Nothing in the workflows did that; it was prevented by design only.

## Options

1. **Keep it by design** and document it.
2. **CODEOWNERS with required review.** The owner is the only code owner, and GitHub does not let an author
   approve their own pull request, so the owner's own pull requests could not merge.
3. **A repository ruleset**: one approving review on `main`, stale approvals dismissed on new commits, and
   the repository admin role allowed to bypass for pull requests only.

## Decision

Option 3 ("main: an approval for every change"). The App is the author of its pull requests, so it can
neither approve nor bypass; approving an agent change becomes an explicit, recorded act by the owner. The
owner's own pull requests merge through the admin bypass. Branch protection keeps the required checks and
includes admins.

## Consequences

- An agent change reaches `main` only through the owner. A test pins the description in the safety model.
- Merging the owner's own pull requests from the command line needs `--admin` (the bypass), never on an
  agent pull request.
- The workflow token still cannot approve pull requests (`can_approve_pull_request_reviews` is false); keep
  it so.
