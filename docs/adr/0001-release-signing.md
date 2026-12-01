# ADR 0001: Manual signing for the release workflow

Date: 2026-12-01. Status: accepted.

## Context

The release workflow signs the app and its widget extension on a GitHub-hosted macOS runner and uploads
the result to TestFlight. Both targets need an App Store provisioning profile; the app's profile must
carry the iCloud container and the app group, the widget's the app group.

## Options

1. **Automatic (cloud-managed) signing.** `xcodebuild -allowProvisioningUpdates` with an App Store
   Connect API key. Nothing but the key is stored. The key needs a role that can create certificates and
   profiles, and Xcode decides what the profile contains.
2. **Manual signing.** The distribution certificate (`.p12`) and one profile per target are stored as
   secrets and installed into a temporary keychain for the job.
3. **fastlane match.** Certificates and profiles encrypted in a second repository.
4. **Xcode Cloud.** Apple signs; no signing secrets in GitHub at all.

## Decision

Manual signing (option 2).

- It is what already works for this app. The automatically managed profile left out the iCloud container,
  which showed up as a sync bug on TestFlight builds; the profiles in use were created explicitly for
  that reason.
- The CI key needs less power: it uploads builds and manages TestFlight, and never creates signing assets.
- The build is deterministic: the profile names are fixed in `scripts/release/ExportOptions.plist`, and
  the job fails with a clear message if a secret holds a different profile.
- `match` adds a Ruby toolchain and a second repository for one developer and two profiles.

## Consequences

- Four signing secrets instead of none, and a yearly renewal of the certificate and profiles. The job
  prints each profile's expiry date on every run.
- Adding a capability (a new entitlement) means regenerating the profile and replacing a secret.
- Local development keeps automatic signing; the manual settings are passed on the command line by the
  workflow only.
- Xcode Cloud stays the fallback if signing on a hosted runner turns out to be unreliable.
