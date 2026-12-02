# Design

The look is a **dark terminal**: black background, dark cards with a thin border, one neon green for the
main action, one neon yellow for Pro and for emphasis. Dark only; there is no light mode.

## Colours

Always through `KountColors` (`Kount/Theme/KountColors.swift`). Never a colour literal in a view.

| Name | Used for |
|---|---|
| `background` | Black, behind everything |
| `cardBackground`, `cardBorder` | Cards and rows |
| `accentGreen` | The main action (+), success, the primary button |
| `accentYellow` | Pro (badge, paywall), emphasis |
| `accentRed` | Destructive actions and errors only |
| `textPrimary`, `textSecondary`, `textTertiary` | Text, from most to least important |

An event's own colour comes from the palette in `Constants.swift` (8 free, 16 with Pro) and is used for that
event's icon, charts and widget. It is never used for controls.

## Type

Always through `KountFonts` (`Kount/Theme/KountFonts.swift`). Counts use the `count…` styles; titles,
body, labels and captions have their own. Counts on the welcome screen, the widgets and the Live Activity
are monospaced.

## Shape, icons, touch

- Cards have a corner radius of 12. The "PRO" badge has 4.
- Icons are SF Symbols, filled variants where one exists.
- **+** gives a medium haptic, **-1** a light one. A new counting action follows the same rule.
- A destructive action asks first, and the question names what will be lost.

## Adding to the app

- **A new screen or sheet** uses the black background and cards; its title is Title Case.
- **A new setting** goes in the Settings section it belongs to (KOUNTR PRO, PRIVACY, DATA, ABOUT). A new
  section needs a reason. Say in the issue whether the setting is free or Pro.
- **A new control that tests or the screenshot run must find** gets an accessibility identifier in
  camelCase (`settingsButton`, `addEventButton`, `whatsNewRow`) and a spoken label.
- **Widgets and the Live Activity** live in `KountWidget/` and cannot use `KountColors` directly today; keep
  their colours equal to the app's (see [known-gaps.md](known-gaps.md)).

## Screens for reference

Every agent pull request carries before-and-after pictures of three screens: the event list, Settings and
What's New. A change to another screen should say in the pull request how it was checked.
