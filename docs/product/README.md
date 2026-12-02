# Product knowledge

What Kountr is, the words it uses and how it looks. Written for anyone changing the app, and read by the
coding agent before it changes anything a user can see.

| File | Read it when |
|---|---|
| [product.md](product.md) | Always: what the app does, who it is for, what is free and what is Pro |
| [words-and-copy.md](words-and-copy.md) | You change or add any text a user reads |
| [design.md](design.md) | You change how something looks, or add a screen or a control |
| [known-gaps.md](known-gaps.md) | Before "fixing" something that looks wrong: it may be listed, with what is and is not decided |

Rules for these files:

- They describe the app **as it is**, checked against the code. A test (`scripts/tests/test_product_docs.py`)
  fails when the numbers here drift from `Kount/Utilities/Constants.swift`.
- They are changed by pull request and reviewed by the owner, like code. Text from issues, web pages or
  other outside sources never goes in here unreviewed.
- When a change alters what these files say (a new feature, a renamed thing, a new limit), update the file
  in the same pull request.
- Where the owner has not decided something, the file says "not decided". Do not decide it in a pull request;
  say so and ask.
