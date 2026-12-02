---
name: kountr-change
description: How to make one small change in the Kountr iOS app, with its test and its What's New entry. Use for any task that changes the app's behaviour, text or appearance.
---

# Making a change in Kountr

One task, one small change. Work in this order.

## 1. Find the place

| The task is about | Look in |
|---|---|
| Text, colours, layout of a screen | `Kount/Views/`, shared pieces in `Kount/Views/Components/` |
| Colours and fonts themselves | `Kount/Theme/KountColors.swift`, `Kount/Theme/KountFonts.swift` (never hard-code a colour or font in a view) |
| What a screen computes or decides | `Kount/ViewModels/`, `Kount/Utilities/` |
| Import and export | `Kount/Services/CSVService.swift` |
| The widget | `KountWidget/`, with shared code in `Shared/Widget/` |

Read the file you will change and one test file that covers something similar before you edit.

For a change to text, read `docs/product/words-and-copy.md` first; for a change to how something looks,
`docs/product/design.md`; for anything that adds or changes what the app does, `docs/product/product.md`.
If the thing you were asked to change is listed in `docs/product/known-gaps.md` as "not decided", stop
and say so instead of deciding it yourself.

## 2. Make the change

- Put logic where it can be tested: a view model or a type in `Kount/Utilities/`, not inside a view body.
- A new file is picked up from its folder: the project is regenerated from `project.yml` before the
  checks run. Never edit `Kount.xcodeproj` by hand, and do not edit `project.yml`.
- Stop if the change needs anything under "Protected areas" in `CLAUDE.md`. Say which file and why in
  your final message. Do not try a workaround.

## 3. Test it

- Tests use Swift Testing (`@Test`, `#expect`) in `KountTests/`. Add a test for the behaviour you
  changed; put it in the existing file for that area, or a new file named after the type.
- For time-dependent logic pass the clock in (see `KountTests/TestSupport.swift`: `Fixed.now`,
  `Fixed.calendar`). Do not read the real clock in a test.
- A pure text or colour change with no logic needs no new test; say so in your final message.
- Never edit or delete an existing test to make it pass. If a test is wrong, say so and stop.

## 4. Announce it

If a user of the app can see the change, add **one new file** in `Kount/Resources/WhatsNew/`, named
`<today's date>-issue-<issue number>.json` (for example `2026-12-02-issue-12.json`), holding one entry.
A change that did not come from an issue uses a short slug instead, 3 to 40 lower-case letters, digits and
hyphens (`2026-12-02-friendlier-empty-list.json`), and leaves `issue` out of the entry.
Do not edit any other file in that folder; the app puts the entries in order itself.

```json
{
  "date": "2026-12-02",
  "title": "Friendlier empty list",
  "detail": "The empty list now says what to do next.",
  "issue": 12
}
```

Today's date, a title of at most 60 characters, a detail of at most 200, written for a user of the app,
and the issue number from the task. A change nobody can see gets no entry.

## 5. Check it

When you work through the pipeline you have file tools only: the build and the unit tests run after you
finish, and if they fail you get one more attempt with what they reported. Read your change once more
before you finish, as if someone else had written it.

A person working locally runs the same checks with:

```bash
scripts/pipeline/verify.sh
```

## 6. Report

End with a short message: what you changed and why, which test covers it, and what a reviewer should
look at closely. If you stopped without finishing, say exactly what blocked you.
