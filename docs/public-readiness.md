# Public-readiness checklist

What must be true before this repository is made public, and the steps that only the owner takes.
Nothing here is done by an agent or by CI.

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

## Owner steps before making it public

Each one changes the repository's settings or visibility, so it is done by hand.

### 1. Create the labels the issue forms apply

A form silently skips a label that doesn't exist.

```bash
gh label create "type:bug" --color D73A4A --description "Something doesn't work" --repo zbencz3/kountr
```

```bash
gh label create "type:feature" --color 34C759 --description "New behaviour" --repo zbencz3/kountr
```

```bash
gh label create "type:chore" --color 8E8E93 --description "No user-visible change" --repo zbencz3/kountr
```

```bash
gh label create "type:copy" --color FFD60A --description "Text or colour change" --repo zbencz3/kountr
```

### 2. Run the history scan one last time

```bash
gitleaks git --no-banner --redact .
```

The history was rewritten once (2026-12-01) to remove an App Store Connect API key ID and issuer ID from
an early `CLAUDE.md`. They were identifiers, not the private key, which was never committed.

**Publish from a fresh repository, not by flipping this one.** A force-push does not delete the old commits
on GitHub: they stay reachable by their hash, and the repository's activity log and pull request history
link to them. Before going public:

1. Rename this repository (for example to `kountr-archive`) and keep it private.
2. Scrub one more line from the history before it is published: early revisions of `CLAUDE.md` contain a
   local checkout path with a user name in it. Search for it, replace it across history, and confirm the
   search comes back empty:

   ```bash
   git grep -I -n "/Users/" $(git rev-list --all) -- CLAUDE.md
   ```

3. Create a new empty `kountr` repository and push the cleaned `main` to it.
4. Do the remaining steps below on the new repository.

### 3. Actions settings (Settings → Actions → General)

- Actions permissions: **Allow owner, and select non-owner, actions**; allow `actions/*` only.
- Workflow permissions: **Read repository contents and packages permissions**.
- Leave **Allow GitHub Actions to create and approve pull requests** off.
- Fork pull request workflows: **Require approval for all external contributors**.

### 4. Make the repository public (Settings → General → Danger Zone)

Before clicking: confirm steps 1 to 3, and that `main` is green.

### 5. After it is public: branch protection on `main`

Branch protection is not available on a private repository on the free plan, so this comes after step 4.

- Require a pull request before merging.
- Require status checks: `Secret scan and script tests` and `Build and unit tests (Xcode 26)`.
- Block force pushes and deletion.
- Do not add any app or bot as a bypass actor.

CI skips changes that touch only Markdown, license files and issue forms. With required checks on, such a
pull request would wait forever; before turning them on, remove the `paths-ignore` block from `ci.yml`
(CI is free on a public repository).

### 6. After it is public: turn the non-blocking jobs on for every pull request

While the repository is private, macOS minutes are metered, so the UI tests and the Xcode 27 job only run
when started by hand (Actions → CI → Run workflow). Once public, they can run on every pull request.
