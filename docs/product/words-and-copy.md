# Words and copy

## The words

| Word | Means | Use |
|---|---|---|
| **Kountr** | The app | Always "Kountr" in anything a user reads. "Kount" is only the name of folders, the bundle and the app group in code |
| **event** | The thing being counted | The main noun in the app: "Add Event", "New Event", "No Events Yet" |
| **count** | How many times it happened | "Coffee is now at 12." |
| **occurrence** | One recorded tap, with its time | Only where single records matter: the history list, the delete confirmation |
| **counter** | Used today in widget names ("Single Counter", "Counter Dashboard") and Shortcuts ("Increment Counter") | Keep these names as they are. In new in-app text say "event". See [known-gaps.md](known-gaps.md) |
| **Kountr Pro** / **Pro** | The paid unlock | "Kountr Pro" on first mention, "Pro" after. Always "one-time purchase" |
| **streak** | Days in a row with at least one occurrence | Shown with a "d": "5d" |

## Style

- **Plain and short.** A subtitle is 3 to 10 words. Say what to do or what happened: "Tap + to count your
  first thing".
- **Title Case** for screen titles, buttons and empty-state titles ("Add Event", "Get Started", "No Events
  Yet"). **Sentence case** for everything that reads as a sentence. **ALL CAPS** only for section headers in
  forms and Settings ("NAME", "PRIVACY", "DATA").
- A full sentence ends with a full stop. A label or a fragment does not.
- No emoji. Icons are SF Symbols.
- No exclamation marks, no "please", no "simply", no "just".
- Talk about the person's things, not the app's internals: "event", not "record" or "entry"; never
  "SwiftData", "CloudKit" or "sync conflict" in user text.
- Numbers in the app and in "What's New" must be true to the code. If the text says "48 icons", the code
  has 48.
- Errors say what happened in one plain sentence, with the technical detail under it, in full
  (see `CLAUDE.md`).

## Examples from the app

| Where | Text |
|---|---|
| Welcome | "Tap to count anything." |
| Empty list | "No Events Yet" / "Tap + to count your first thing" |
| Delete confirmation | "Delete "Coffee" and all 12 occurrences?" |
| Siri | "Coffee is now at 12." / "That event no longer exists." |
| Lock | "Kountr is locked" |
| Paywall | "Unlock Everything" / "One-time purchase. No subscriptions." |

## What's New entries

Written for the person using the app, not for developers. Title at most 60 characters, detail at most 200.
Say what changed for them: "With no events yet, the main screen now says what to do next", not "Updated
EmptyStateView copy".

Each entry is its own file in `Kount/Resources/WhatsNew/` (the naming rule is in `CLAUDE.md`). A change adds
a file; it never edits another change's entry.

## Languages

English only today. All text is written directly in the views; there is no translation file. Adding a
language is a decision for the owner.
