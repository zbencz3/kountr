# Deciding the gates from n8n

The pipeline has two places where the owner decides: **Gate A** (an issue may go to the agent) and
**Gate B** (a release may go to external testers). Both are decided on GitHub. This page describes an
optional layer on top: two [n8n](https://n8n.io) workflows that tell the owner when a gate is waiting and
let him decide from a small form. GitHub stays the record and the fallback: every decision is made through
the GitHub API with the owner's own token, and deciding on GitHub works whether n8n runs or not.

The workflow exports are in [`docs/n8n/`](n8n/). They run on a local, self-hosted n8n (2.50) on the owner's
Mac, reachable from that Mac only.

## The two workflows

**Kountr gates: watch** ([export](n8n/kountr-gates-watch.json)). Every 2 minutes:

1. Read the repository variable `N8N_GATES`. Anything but `on` stops the run.
2. List `release.yml` runs in the `waiting` state on `main` (Gate B), and keep only their run numbers.
3. Ask GraphQL for open issues labelled `ready-for-gate` without `agent:go` (Gate A): numbers and label
   names only.
4. Compare with what it saw last time (workflow static data) and send one push per newly waiting gate,
   with a link to the form.

**Kountr gates: decide** ([export](n8n/kountr-gates-decide.json)). A form with four fields: gate, number,
approve or reject, and the code from the push. Then:

1. Check the code. It is a random value read from a private file when n8n starts and sent only in the push
   to the owner's phone, so a web page that makes the owner's browser post to the local form cannot know it.
   A wrong code does nothing.
2. Read `N8N_GATES` again. Off means the answer page says so and nothing happens.
3. Look the gate up on GitHub: the run's pending deployments (Gate B) or the issue's state and labels
   (Gate A).
4. Act only if GitHub says that gate is really waiting:
   - Gate B: the pending deployment must be for the `testflight-external` environment and approvable by
     the token's user. Approve or reject it, with the comment "Approved in n8n (Kountr gates)".
   - Gate A: the issue must be open, labelled `ready-for-gate` and not yet `agent:go`. Approve adds
     `agent:go` (which starts Gate A's freeze, exactly as if the owner had added the label); reject removes
     `ready-for-gate`.
5. The answer page says what happened. If GitHub refused, it shows GitHub's status code and message,
   untrimmed.

**Kountr gates: errors** ([export](n8n/kountr-gates-errors.json)). Both workflows above name it as their error
workflow. When either fails (GitHub unreachable, the token expired, an unexpected answer), it pushes which
workflow and which step failed, with n8n's own error message untrimmed and a link to the failed execution.
At most one push an hour for the same failure, saying how many repeats it held back, so an expired token is
one push rather than 720 a day. Its only output is the push; it holds no credential.

## Why this is safe

- **No model runs in n8n.** Both workflows are fixed code: HTTP requests and a few lines of JavaScript.
  Nothing in them interprets text, so a crafted issue or commit message cannot steer them.
- **Numbers, states and labels only.** The GraphQL queries ask for nothing else. The one REST response that
  carries commit text (the list of waiting runs) is reduced to run numbers in the very next node.
- **A narrow token.** Fine-grained, for this repository only: Actions read, Deployments read and write,
  Issues read and write, Variables read. It cannot push code, merge, change settings or read secrets.
- **Only real, waiting gates.** Decide re-checks the gate on GitHub at the moment of the decision; a
  stale link or a mistyped number does nothing.
- **The owner decides.** The form is the owner's decision, made with the owner's token; GitHub's own rules
  still apply (Gate A only counts the owner's label; Gate B's environment only accepts its reviewer).
- **Local only, and a code.** n8n listens on 127.0.0.1, so the form cannot be reached from the network. A
  web page the owner visits could still try to make the browser post to it; the code from the push stops that.
- **No stray text kept.** Successful watch runs are not saved, and failed ones are not either (the error
  workflow carries the failure); a GitHub reply without data is treated as a failure, so a hiccup cannot make
  the watch forget what it pushed and push it all again.

`scripts/tests/test_n8n_gates.py` pins these properties on the exports: no AI or agent nodes, the switch
read first in both workflows, only the GitHub credential, only the push address read from the environment,
the waiting-runs list reduced to numbers, the code checked before anything else in Decide, the write step
reachable only after the checks, and the error
workflow attached to both, without a credential, limited to one push an hour per failure.

## Switching it off

Any one of these is enough:

1. `gh variable set N8N_GATES --body off --repo zbencz3/kountr` (both workflows check it on every run).
2. Unpublish either workflow in the n8n editor.
3. Stop n8n on the Mac (`launchctl bootout gui/$(id -u)/com.zsolt.kountr-n8n`).
4. Revoke the token on GitHub.

## Setting it up elsewhere

Import both exports, create a "GitHub API" credential with a token as above and select it on the GitHub
nodes, set the push node's URL (here it is read from the `BZAP_URL` environment variable, so the address
never sits in the workflow), set `GATE_CODE` to a random value in n8n's environment, set `N8N_GATES` to `on`, and publish all three workflows. The error workflow
must be published too: n8n 2.x runs an error workflow only when it is published (its log says "is not active
and cannot be executed" otherwise). Re-importing a workflow unpublishes it; publish it again afterwards.
