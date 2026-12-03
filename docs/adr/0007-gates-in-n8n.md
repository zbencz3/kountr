# ADR 0007: The gates can be decided from a local, model-free n8n

Date: 2026-12-03. Status: accepted.

## Context

The owner decides at two gates, on GitHub. Without watching GitHub, a waiting gate goes unnoticed for hours
(the pilot's median time from pull request to merge was 9 hours against 36 minutes to produce it). The
first plan was Telegram buttons behind a small serverless receiver; that was dropped as hard to demo. An
n8n workflow was the planned replacement, left to the end.

## Options

1. **n8n Cloud.** Always on, a public URL. A paid plan above the project's budget.
2. **n8n on a small server.** Always on and cheap, but a server to secure and keep updated.
3. **n8n on the owner's Mac** under launchd, listening on 127.0.0.1, polling GitHub instead of receiving
   webhooks.

And for what it may do: notify only, or notify and decide through the GitHub API.

## Decision

Option 3, notify and decide ([n8n-gates.md](../n8n-gates.md)). The workflows are fixed code with no model;
they read numbers, states and labels only; the token is fine-grained and narrow; a decision is made only for
a gate GitHub reports as waiting; a repository variable switches both off. n8n's own AI assistant is kept
out of this instance, because it could edit and run the workflow that approves gates.

## Consequences

- Works only while the Mac is awake. GitHub stays the record and the fallback; nothing depends on n8n.
- The approval is made with the owner's token, so GitHub records it as the owner's, with a comment naming
  n8n.
- A test pins the safety properties on the exported workflows.
