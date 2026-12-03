# The release train

How a commit on `main` becomes a TestFlight build, who is allowed to hold which credential, and the
one-time setup that only the owner does. The workflow is [`release.yml`](../.github/workflows/release.yml).

## What happens

```mermaid
flowchart LR
    main([main]) --> plan[Plan<br/>build number, draft notes]
    plan --> build[Archive, sign, upload]
    build --> tag[Tag the commit]
    build --> notes[Wait for processing<br/>set What to Test]
    notes --> internal([Internal testers])
    notes --> gate{{Gate B<br/>owner approves}}
    gate --> external[Add to external group<br/>beta review]
    build -. on failure .-> issue[Open an issue]
```

1. **Plan.** The build number is `YYMMDDNN` (UTC date plus a counter), one above the highest release tag
   for that day. It is passed to `xcodebuild` at build time; nothing is committed to `main`. A commit that
   already carries a release tag is not built again. The tester notes are drafted from the titles of the
   pull requests merged since the previous release tag.
2. **Archive, sign, upload.** Manual signing with the Apple Distribution certificate and one App Store
   profile per target (app and widget). Before uploading, the job asks App Store Connect whether the build
   number exists and stops if it does. The upload is attempted once.
3. **Tag.** `v<version>-build<number>` on the released commit, pushed only after the upload succeeded.
4. **Notes.** Waits until Apple has processed the build, then sets "What to Test". The internal group has
   access to every build, so internal testers get it without a further step.
5. **Gate B.** The external job waits for approval on the `testflight-external` environment. Test the
   build from TestFlight first, and edit the notes in App Store Connect if they need it.
6. **External.** Adds the build to the external group and, when Apple asks for one, submits it for beta
   review.

If any step fails, the run stops, nothing is retried, and an issue is opened with the failed step and a
link to the log. Rejecting the approval at Gate B is a decision, not a failure: it opens no issue.

Only one build runs at a time, and a build is never cancelled halfway. A run that is waiting at Gate B
does not hold up the next release.

## Who holds what

| Job | Runner | Credentials | Reads |
|---|---|---|---|
| Plan | Linux | none | git history |
| Archive, sign, upload | macOS | certificate, profiles, App Store Connect key | the checked-out code of `main` |
| Tag | Linux | permission to push a tag | nothing else |
| Released | Linux | permission to comment on and label issues | merge commit subjects and GitHub's closing references (numbers only) |
| Notes | Linux | App Store Connect key | the drafted notes, as data |
| External | Linux | App Store Connect key, after approval | nothing else |
| Report | Linux | permission to open an issue | the run's job list |
| Notify | Linux | a Telegram bot token | the tag and the run's link |

- The signing job never sees issue text, pull request text or artifacts from other workflows.
- After the tag, each issue whose change is in the build gets one comment ("With testers in build N") and the
  `released` label. The issues come from the merged pull requests' closing references, so only issues a pull
  request said it closes are told.
- Pull request titles do reach the notes job. They are reduced to plain ASCII text with a length cap by
  ordinary code (`scripts/release/plan.py`), carried base64-encoded, and sent as one JSON field. No model
  runs anywhere in this workflow and the text is never evaluated by a shell.
- Credentials are written to the runner's temporary directory with owner-only permissions and removed at
  the end of the job, including when it fails.

## Signing: why manual profiles

Decision record: [`adr/0001-release-signing.md`](adr/0001-release-signing.md). In short: Xcode's
automatically managed profile did not include the app's iCloud container, and automatic signing in CI
needs an API key that may create certificates and profiles. Manual signing needs only a key that can
upload and manage TestFlight builds.

Local builds are unchanged: `project.yml` sets `PROVISIONING_PROFILE_SPECIFIER` from two build settings
(`KOUNTR_APP_PROFILE`, `KOUNTR_WIDGET_PROFILE`) that are empty unless the release workflow passes them.

## Telegram messages

When a build reaches internal testers, when the external step is waiting for approval, when it has been
approved and run, and when the train stops, the owner gets a short Telegram message with the tag and a
link to the run ([`scripts/pipeline/notify.py`](../scripts/pipeline/notify.py)).

- The message is a fixed sentence plus values the pipeline computed itself. Nothing a stranger wrote is
  ever sent, and a message can only link into GitHub.
- It is a pointer, not a control: decisions are still made in GitHub. Approve and Reject buttons are a
  later step.
- A message that cannot be sent is a warning in the log, never a failed release. Without the two secrets
  the job says "not configured" and does nothing.

Setup: create a bot with BotFather, send it one message from your account, and store the token and your
chat ID in an environment named `notify`, restricted to `main`:

```bash
gh secret set TELEGRAM_BOT_TOKEN --env notify --repo zbencz3/kountr
```

```bash
gh secret set TELEGRAM_CHAT_ID --env notify --repo zbencz3/kountr
```

Not verified yet: no message has been sent to Telegram; the sending code is tested against a fake server.

## One-time setup (owner only)

Nothing below is done by CI or by an agent. Secret values are piped straight from a file into `gh`; they
are never typed into a chat, a commit or a shell history.

**Environments need a public repository** (or a paid plan). On a free private repository there are no
environments, so no environment secrets and no approval step. Do this after the repository is public.

### 1. Create the two environments

Repository → Settings → Environments:

- `testflight-internal`: deployment branches "Selected branches" → `main`. No reviewers.
- `testflight-external`: deployment branches → `main`, and **Required reviewers** → yourself.
  With one owner, GitHub cannot stop you approving your own run; the gate is a deliberate pause, not a
  second pair of eyes. An approval that is not given within 30 days expires and the job fails.

### 2. An App Store Connect API key for CI

Create a key used only by this workflow (Users and Access → Integrations → App Store Connect API), so it
can be revoked without touching anything else. Role: App Manager. A team key covers every app in the
account; there is no per-app scope. Download the `.p8` once.

```bash
base64 -i ~/Downloads/AuthKey_XXXXXXXXXX.p8 | gh secret set ASC_PRIVATE_KEY_BASE64 --env testflight-internal --repo zbencz3/kountr
```

```bash
gh secret set ASC_KEY_ID --env testflight-internal --repo zbencz3/kountr
```

```bash
gh secret set ASC_ISSUER_ID --env testflight-internal --repo zbencz3/kountr
```

`gh` asks for the value when none is piped in. Repeat the three commands with
`--env testflight-external`.

### 3. The distribution certificate and the two profiles

Export the "Apple Distribution" certificate **with its private key** from Keychain Access as a `.p12`,
with a password of its own.

```bash
base64 -i ~/Desktop/distribution.p12 | gh secret set DIST_CERT_P12_BASE64 --env testflight-internal --repo zbencz3/kountr
```

```bash
gh secret set DIST_CERT_PASSWORD --env testflight-internal --repo zbencz3/kountr
```

```bash
base64 -i "$HOME/Library/MobileDevice/Provisioning Profiles/kountr-auto.mobileprovision" | gh secret set APP_PROFILE_BASE64 --env testflight-internal --repo zbencz3/kountr
```

```bash
base64 -i "$HOME/Library/MobileDevice/Provisioning Profiles/kountr-widget-auto.mobileprovision" | gh secret set WIDGET_PROFILE_BASE64 --env testflight-internal --repo zbencz3/kountr
```

Delete the `.p12` afterwards. The workflow checks each profile's name against `APP_PROFILE_NAME` and
`WIDGET_PROFILE_NAME` at the top of `release.yml` and prints its expiry date. The same two names are in
`scripts/release/ExportOptions.plist`; change both places together. Profiles and the certificate expire
yearly; replace the secrets when they are renewed.

### 4. Repository variables

```bash
gh variable set ASC_APP_ID --repo zbencz3/kountr
```

The app's numeric Apple ID (App Store Connect → App Information).

Optional, later:

```bash
gh variable set EXTERNAL_TESTER_GROUP --body "External Testers" --repo zbencz3/kountr
```

```bash
gh variable set RELEASE_ON_MERGE --body true --repo zbencz3/kountr
```

Until `EXTERNAL_TESTER_GROUP` is set the external job is skipped. Until `RELEASE_ON_MERGE` is `true` a
release starts only by hand (Actions → Release → Run workflow, on `main`).

### 5. Before the first external build

Apple reviews the first external build of a version. In App Store Connect → TestFlight:

- Create the external group (the name goes in `EXTERNAL_TESTER_GROUP`) and add testers.
- Test Information: beta app description, feedback email, and the review contact (name, phone, email).

## When a release stops

The opened issue names the failed step. Then:

- **Failed before "Upload to App Store Connect":** nothing reached Apple. Fix the cause and run again.
- **Failed in or after the upload:** check App Store Connect for the build first. If it is there, the next
  run would pick the same number on the same day and stop at the "not in App Store Connect yet" check by
  design; push the tag by hand (`git tag -a v<version>-build<number> <sha>` and `git push origin <tag>`)
  so the plan moves on. That commit is then treated as released, so set its tester notes and add it to
  the external group by hand in App Store Connect.
- **Do not use "Re-run jobs" on a release run.** Start a new run instead. A re-run reuses the old plan;
  the build job notices when the tags have moved and stops, but a new run is always the clean way.
- **Apple rejected the build during processing:** the reason is in Apple's email, not in the API.

To stop all releases: Actions → Release → "Disable workflow", or revoke the CI key in App Store Connect.

## What has run, and what has not

**First release: 2026-12-01, `v1.0-build26120101`.** Started by hand on `main`. Plan, archive, sign, upload,
tag and tester notes all passed on the first attempt, in about five and a half minutes from start to
"available to internal testers" (three minutes of that on the macOS runner). Checked afterwards against
App Store Connect: the build is processed and in internal testing, and "What to Test" holds the drafted
notes.

That run confirmed the parts that could not be tested locally: the keychain import on a hosted runner,
`altool` with a key made for CI, the build-number check, and setting the notes.

**Not run yet:** the external step. It needs an external tester group and the TestFlight test information
(section 5 above), and then covers three things that are still untested: the approval on
`testflight-external`, adding a build to a group, and the beta review submission. The failure path (a
stopped run opening an issue) has not been exercised either.
