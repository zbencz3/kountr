# Known gaps

Things in the app that are inconsistent or unfinished, written down so nobody "fixes" them by accident or
copies them by mistake. Each line says whether a fix is decided. **"Not decided" means: do not change it in
passing; it needs an issue and the owner's answer.**

| # | What | Where | Status |
|---|---|---|---|
| 1 | The small widget's empty state says "Add events in Kount"; the app's name is "Kountr" (the medium widget says it correctly) | `KountWidget/KountWidget.swift` | A plain mistake. Fix welcome |
| 2 | "event" and "counter" both name the same thing (widget names, Shortcuts, two Pro hints say "counters") | Widgets, App Intents, Settings, welcome screen | Not decided. Renaming a widget or a Shortcut can break what people have set up |
| 3 | The paywall lists iCloud sync as a Pro feature; in the code sync is on for everyone | `ProPaywallView.swift`, `KountApp.swift` | Not decided: is sync free (fix the text) or Pro (protected code)? |
| 4 | The paywall says export is "as JSON"; CSV export is Pro too | `ProPaywallView.swift` | Text can be corrected once #3 is settled |
| 5 | The paywall can show a hint written for developers (about App Store Connect and the sandbox) to a user | `ProPaywallView.swift` | Should be hidden from users. Touches the purchase flow: needs the owner |
| 6 | Text sizes are fixed, so the app does not follow the system's larger text setting | `KountFonts.swift` | Not decided. A real accessibility gap, and a bigger change than it looks |
| 7 | Few controls have accessibility identifiers or spoken labels | Most views | Add them when touching a view; no blanket pass without an issue |
| 8 | Widgets repeat colour values instead of sharing the app's | `KountWidget/` | Not decided |
| 9 | The rules say counts are monospaced; `KountFonts` has no monospaced style, views do it by hand | `KountFonts.swift` | Not decided |
| 10 | English only, text written directly in the views | All views | Owner's decision (see words-and-copy.md) |
| 11 | There is no setting to turn haptics off | Settings | A reasonable small feature; needs a free-or-Pro answer |
