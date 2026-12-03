# ADR 0004: The task is frozen, with a hash, when the owner approves it

Date: 2026-12-01 (Gate A); extended 2026-12-02 (revision requests). Status: accepted.

## Context

Issues and comments are public text: anyone can edit an issue after it was approved, or comment with
instructions for the agent. The agent must work on what the owner approved, nothing more.

## Options

1. **Read the live issue** at each step. Simple, and open to edits after approval.
2. **Read the live issue but only the owner's comments.** Still open to the owner's account being used
   from a compromised session, and the issue body stays editable.
3. **Freeze at approval.** When the owner adds `agent:go`, a job snapshots the cleaned title and body,
   writes them with a SHA-256 hash into a bot comment, and every later step reads the snapshot and checks
   the hash.

## Decision

Option 3, for the task (Gate A) and later for the owner's "Request changes" review, which is frozen the
same way before the agent revises (`revise.yml`, at most two rounds). Labels added by the workflow's own
token start no workflows, so the pipeline cannot approve its own work; anyone else's `agent:go` is removed.
The snapshot is taken from the event payload and tied to the text triage read.

## Consequences

- Editing an approved issue changes nothing; a changed task needs a new approval.
- Text is cleaned before freezing (HTML comments, hidden blocks, invisible and direction characters,
  Markdown that renders as nothing), so the model sees what a reader sees. Cleaning is best effort; the
  other layers do not depend on it.
- The same idea carries to the feature breakdown: the proposed task list is hash-checked before issues are
  created from it.
