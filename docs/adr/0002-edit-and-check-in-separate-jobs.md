# ADR 0002: The agent edits in one job; its code runs in another, with no secrets

Date: 2026-12-02. Status: accepted.

## Context

An agent attempt has two halves: the model edits files (it needs the model credential), and the result is
built and tested (that runs code the agent wrote). The first design ran the checks as a child process of the
agent run with the credential removed from the environment. A security review before the first real run
found that this was true of the environment and false as a security property: a process of the same user
can read its parent's memory, and in the publish job a `json.py` in the patch would have been imported next
to the App token.

## Options

1. **One job, credential stripped from the checks' environment.** Simple; the agent can iterate on test
   failures in one process. Fails the review above.
2. **A Stop hook runs the checks** (what the spec first said). Runs inside the agent's process: the same
   problem.
3. **Two jobs per attempt.** An edit-only job (Linux, the model credential, file tools only, no shell, no
   network) uploads a patch; a check job (macOS, no secrets at all) applies it, builds, tests and takes
   screenshots. A retry is a fresh attempt, not a resumed process.

## Decision

Option 3 (`agent-attempt.yml`), under the rule that governs the whole pipeline: no job holds untrusted
text, secrets and a way to write or reach the network at the same time. The agent runs in Claude Code's
restricted mode with an explicit tool allowlist (Read, Glob, Grep, Edit, Write) and `--strict-mcp-config`.

## Consequences

- The agent cannot run the tests mid-attempt; it gets at most two attempts, each with the previous failure
  as input.
- A macOS runner per attempt: the slowest and least available part of the loop (three runs in the pilot
  never got a machine; `rerun.yml` restarts those, at most twice).
- The check job's result is the agent's own report: code it wrote ran there. CI on the pull request and
  the owner's review remain the gates.
