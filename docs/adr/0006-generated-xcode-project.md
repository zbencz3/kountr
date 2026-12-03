# ADR 0006: The Xcode project is generated, not committed

Date: 2026-12-03. Status: accepted.

## Context

`Kount.xcodeproj/project.pbxproj` lists every source file. Each agent change that adds a file changed it,
and two agent pull requests open at the same time conflicted in it, even when their Swift changes did not
touch each other. A first fix handed the regenerated file between jobs with a hash; the conflicts remained.

## Options

1. **Keep it committed** and redo overtaken pull requests (`redo.yml`). Works, at the cost of a run each time.
2. **Xcode 16 synchronized folders**: the project follows the folders on disk. Keeps a committed project and
   is a bigger migration.
3. **Generate it with XcodeGen** from `project.yml` in every build job, and stop tracking it.

## Decision

Option 3 (XcodeGen 2.44.1, `xcodeVersion` pinned in `project.yml`). The owner chose it over keeping the file
committed.

## Consequences

- Agent pull requests no longer conflict over the project; a new file only needs to be in a listed folder.
- Locally, run `xcodegen generate` after pulling.
- Every build job installs and runs XcodeGen first; a test caught a manual job that built without it.
