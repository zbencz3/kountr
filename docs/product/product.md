# What Kountr is

Kountr is an iPhone app for counting how often something happens. You make an **event** ("Coffee",
"Ran 5 km", "Called Mum"), tap **+** each time it happens, and Kountr keeps every tap with its time.
The tagline is "Tap to count anything."

## Who it is for

One person tracking their own habits or happenings, who wants the tap to be instant and the data to stay
theirs. Not a team tool, not a goal or coaching app.

## Principles

1. **One tap to count.** Counting is the main action and must never get slower or harder to reach.
2. **Every tap is a record.** A count is the number of recorded occurrences, each with its time. Nothing is
   ever a bare number that could drift from its history.
3. **Private by default.** No account, no analytics. Data lives on the device and in the person's own iCloud.
4. **Everywhere iOS lets it be.** Widgets, the Lock Screen, the Dynamic Island, Siri and Shortcuts are first
   class, not extras.
5. **Small on purpose.** There are no goals, targets, reminders, step sizes or custom amounts. A request
   for one of these is a product decision for the owner, not a small feature.

## What it does

| Area | What the user gets |
|---|---|
| Events | Name, optional subtitle, icon and colour. Reorder, edit, delete (with a confirmation that names the number of occurrences) |
| Counting | **+** on a row adds one occurrence (medium haptic). **-1** in the row's context menu removes the latest one (light haptic) |
| Detail screen | Notes, an activity chart, a cumulative chart, a past-year grid, statistics (total, first, last, average per week, streak, best streak) and the history list, where single occurrences can be deleted |
| Widgets | "Single Counter" (small, and the Lock Screen sizes) and "Counter Dashboard" (medium, up to 3 events, each with a working +1) |
| Live Activity | "Pin to Lock Screen" shows one event on the Lock Screen and in the Dynamic Island. One event at a time |
| Siri and Shortcuts | Increment, decrement, get the count, get statistics, create an event |
| Data | Export as JSON or CSV, import from CSV |
| Privacy | Optional Face ID or Touch ID lock |
| Other | A one-screen welcome, a "What's New" list in Settings |

## Free and Pro

Pro is a **one-time purchase**, never a subscription.

| | Free | Pro |
|---|---|---|
| Events | 3 | Unlimited |
| Icons | 8 | 48 |
| Colours | 8 | 16 |
| Notes on an event | No | Yes |
| Charts, past-year grid, statistics | No (the history list stays) | Yes |
| "Counter Dashboard" widget | No | Yes |
| Face ID lock | No | Yes |
| Export (JSON and CSV) | No | Yes |
| Import from CSV | Yes | Yes |

A free user who reaches a limit sees the paywall as a sheet; locked rows carry a yellow "PRO" badge.

**What is free and what is Pro is the owner's decision.** The code that decides it
(`ProGate.swift`, `PurchaseManager.swift`, the StoreKit files) is protected: a change there needs the
owner. A new feature needs an explicit "free or Pro?" answer in the issue before work starts.

## What a change must not break

- Counting stays one tap, with its haptic.
- A count always equals the number of stored occurrences.
- The widget and the app show the same numbers (they share one store).
- No network calls other than Apple's own (iCloud, the App Store).
- Every user-visible change gets an entry in "What's New" (see `CLAUDE.md`).
