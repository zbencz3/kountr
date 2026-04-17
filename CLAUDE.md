# CLAUDE.md — Kount

## Project Goal

**Kount** — an event counter/tracker app for iOS. Users create named events, tap to increment, and visualize history via charts. Dark claude/terminal aesthetic.

Components:
1. **iOS app** (SwiftUI) — event list, detail with charts, add/edit, settings
2. **Widget Extension** (WidgetKit) — home screen widget with interactive +1 button

## Key Commands

```bash
# Generate Xcode project
xcodegen generate

# Build
xcodebuild -project Kount.xcodeproj -scheme Kount -sdk iphonesimulator -destination 'platform=iOS Simulator,name=iPhone 16' build

# Test
xcodebuild -project Kount.xcodeproj -scheme KountTests -sdk iphonesimulator -destination 'platform=iOS Simulator,name=iPhone 16' test

# Archive + upload to App Store
xcodegen generate
xcodebuild -project Kount.xcodeproj -scheme Kount -sdk iphoneos -destination generic/platform=iOS -allowProvisioningUpdates -archivePath /tmp/Kount.xcarchive archive
xcodebuild -exportArchive -archivePath /tmp/Kount.xcarchive -exportOptionsPlist /tmp/ExportOptions.plist -exportPath /tmp/KountExport -allowProvisioningUpdates
xcrun altool --upload-app -f /tmp/KountExport/Kount.ipa -t ios --apiKey <ASC_KEY_ID> --apiIssuer <ASC_ISSUER_ID>
```

## Pre-Commit Gate

**Always** build + run tests before committing. Never skip this, never use `--no-verify`. If either fails, fix the issue before committing.

## Commit Convention

Use conventional commits: `feat|fix|refactor|chore|docs|test: short description`

Keep commits small and focused — one concern per commit.

## Push Policy

**Batch pushes** — commit freely during work sessions, then push once when a batch is ready. Ask user before pushing.

## File Size Limit

Target ~500 lines per file. When touching a file over 500 LOC, split out the section being modified.

## Testing Discipline

Write or update tests in the same commit as the feature, especially for:
- Data model operations (CRUD, relationships)
- Business logic (streak calculation, statistics)
- SwiftUI view models

## Blast Radius

- Prefer small, focused changes over large multi-file rewrites
- Don't refactor surrounding code when fixing a bug
- Don't add features beyond what was requested
- No over-engineering: three similar lines > premature abstraction

## UI Style

**Dark claude/terminal style**:
- Black background, dark card backgrounds, subtle borders
- Neon green primary accent, neon yellow secondary accent
- White/gray text hierarchy
- Monospaced fonts for counts and technical content
- Minimal, high-contrast design

Colors are in `KountColors` enum. Fonts are in `KountFonts` enum. Never hardcode color/font values in views.

## i18n & Localization

- Three locales: en, ro, hu (infrastructure ready, English content only for v1)
- Hungarian uses family-name-first order — use `formatName()` helper
- Romanian: formal/polite form (dvs.), not informal (tu)

## Version Numbering

Use `YYMMDDNN` format for `CURRENT_PROJECT_VERSION` (build number):
- `YY` = 2-digit year, `MM` = month, `DD` = day, `NN` = build number for that day

Example: `2604161` = 2026-04-16, build 1

`MARKETING_VERSION` stays semantic (e.g., `1.0`, `1.1`).

## App Store Release Workflow

1. Bump version in project.yml
2. Run all tests
3. Archive and upload (see Key Commands)
4. Create version via ASC API
5. Take and upload screenshots BEFORE submitting
6. Submit for review

## Parallel Agents

Use subagents for independent work.

**Model selection per agent:**
- `model: "haiku"` — simple file searches, grep-like lookups
- `model: "sonnet"` — code exploration, summarizing modules
- Default (Opus, inherited) — complex analysis, planning, code review
