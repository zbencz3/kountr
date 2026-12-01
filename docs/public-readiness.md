# Public-readiness checklist

What had to be true before this repository was made public, how it was published, and the settings that
remain for the owner. Nothing here is done by CI or by the pipeline's agents.

## Done in the repository

| Item | State |
|---|---|
| Standalone `CLAUDE.md`: no private imports, local paths or pointers to private files | done |
| Unit tests for models, view models, CSV, purchases and the widget snapshot | done (purchase and refund tests run locally only; see `ci.yml`) |
| Coverage gate on the logic layer with a committed floor that may only go up | done |
| Secret scan of the full history in CI (gitleaks, pinned and checksum verified) | done |
| Split license: app all rights reserved, pipeline MIT | done |
| CI on pull requests with pinned Xcode, simulator, XcodeGen and action SHAs | done |
| Issue forms for bug, feature, chore and text or colour change; blank issues off | done |
| No debug unlock or Pro bypass: Pro comes only from StoreKit-verified entitlements | checked |

## How it was published (2026-12-01)

The repository was published **from a fresh repository**, not by changing the visibility of the original.
A force-push does not delete old commits on GitHub: they stay reachable by hash, and the activity log and
pull request history link to them. So the original was renamed and kept private, and a cleaned copy of the
history was pushed to a new repository with the same name.

What the cleaning changed, across every commit:

- An App Store Connect API key ID and issuer ID in an early `CLAUDE.md` were replaced with placeholders.
  They were identifiers, not the private key, which was never committed.
- A local checkout path in early `CLAUDE.md` revisions was removed.
- Commit author emails were replaced with the owner's GitHub no-reply address.
- Co-author trailers were removed from commit messages.

File contents at the tip of each branch are byte-identical to the originals (same tree hashes). Commit
hashes differ. Pull request #1 of the original repository (phase 1) exists here only as its merge commit.

Checks run on the cleaned history before the visibility change: gitleaks over all commits, and searches
of every revision for personal email addresses, local paths and the two identifiers.

## Settings applied at publish time

| Setting | Value |
|---|---|
| Issue labels `type:bug`, `type:feature`, `type:chore`, `type:copy` | created (a form silently skips a label that doesn't exist) |
| Default workflow token permissions | read-only; workflows may not create or approve pull requests |
| Allowed actions | GitHub-owned actions only (`actions/*`) |
| Workflows from outside contributors | need approval for all external contributors |
| Secret scanning and push protection | on |
| Dependency vulnerability alerts | on |

## Still for the owner

### 1. Branch protection on `main`

Settings → Branches (or Rules → Rulesets):

- Require a pull request before merging.
- Require status checks: `Secret scan and script tests` and `Build and unit tests (Xcode 26)`.
- Block force pushes and deletion.
- Do not add any app or bot as a bypass actor.

Turn the required checks on only after the change that makes CI run on every pull request is merged.
Before that, CI skipped pull requests that touch only Markdown, license files and issue forms, and such a
pull request would wait for its checks forever.

### 2. Two-factor authentication on the owner's GitHub account

The account is the one key to everything here: whoever controls it can merge to `main` and start a
release. Check Settings → Password and authentication.

### 3. The release train's environments and secrets

See [release.md](release.md), "One-time setup".

### 4. Optional: run the UI tests and the Xcode 27 job on every pull request

They are started by hand today (Actions → CI → Run workflow) because macOS minutes were metered while the
repository was private. On a public repository they are free.
