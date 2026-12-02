#!/usr/bin/env python3
"""Clean text written by strangers before a model, a comment or a log sees it.

Issue titles and bodies are data that describes a task. They are never instructions. Cleaning does not
make them trustworthy; it removes the cheap tricks: text hidden in HTML comments and in Markdown
constructs that render as nothing, invisible and direction-changing characters, and control sequences.
The aim is that the model sees what a reader of the issue page sees. That cannot be guaranteed for
every Markdown trick, which is why the owner approves, and every later step works from, the cleaned
text itself (see snapshot.py).
"""
from __future__ import annotations

import re
import unicodedata

MAX_TITLE = 200
MAX_BODY = 6000

# Zero-width and direction-control characters, word joiners, the byte-order mark, and the Unicode "tag"
# block that can spell out invisible ASCII.
_INVISIBLE = re.compile("[­͏؜ᅟᅠ឴឵᠎ -‏ -  -⁯ㅤ﻿ﾠ]|[\U000e0000-\U000e007f]")
_HTML_COMMENT = re.compile(r"<!--.*?(-->|\Z)", re.DOTALL)
_HIDDEN_BLOCK = re.compile(r"<(details|script|style|template)\b.*?(</\1\s*>|\Z)", re.DOTALL | re.IGNORECASE)
_TAG = re.compile(r"</?[A-Za-z][^>\n]*>")
# Markdown that renders as nothing: link reference definitions, including the `[//]: # (comment)` idiom.
_REFERENCE = re.compile(r"^[ \t]{0,3}\[[^\]\n]*\]:.*$", re.MULTILINE)


def clean_text(text: str | None, limit: int) -> str:
    """Multi-line text with hidden content removed. Line breaks are kept; the length is capped."""
    text = unicodedata.normalize("NFKC", text or "")
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    # Invisible characters go first: one hidden inside "<​/task>" would otherwise shield the tag.
    text = _INVISIBLE.sub("", text)
    text = "".join(ch for ch in text if ch == "\n" or ch == "\t" or unicodedata.category(ch)[0] != "C")
    # Repeat until nothing changes: removing one tag from "<</task>/task>" leaves another behind.
    previous = None
    while previous != text:
        previous = text
        text = _HTML_COMMENT.sub("", text)
        text = _HIDDEN_BLOCK.sub("", text)
        text = _TAG.sub("", text)
    text = _REFERENCE.sub("", text)
    text = re.sub(r"[ \t]+\n", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    if len(text) > limit:
        text = text[:limit].rstrip() + "\n[cut: the text was longer than the pipeline reads]"
    return text


def clean_title(text: str | None) -> str:
    return plain_line(text, MAX_TITLE)


def clean_body(text: str | None) -> str:
    return clean_text(text, MAX_BODY)


def plain_line(text: str | None, limit: int) -> str:
    """One line of plain text that is safe to post in a comment: no links, mentions or markup."""
    text = clean_text(text, limit * 4)
    text = re.sub(r"\s+", " ", text)
    text = re.sub(r"@(?=\w)", "", text)  # no notifications to people an issue happens to name
    text = re.sub(r"[`*_~|<>\[\]#!]", "", text)
    text = re.sub(r"([a-z][a-z0-9+.-]*://|www\.)\S+", "(link removed)", text, flags=re.IGNORECASE)
    text = text.strip()
    if len(text) > limit:
        text = text[: limit - 3].rstrip() + "..."
    return text


def delimiter(name: str) -> str:
    """A tag name for fencing untrusted text in a prompt that the text cannot have predicted."""
    import secrets

    return f"{name}-{secrets.token_hex(8)}"


def fence(text: str) -> str:
    """Wrap text in a code fence that the text itself cannot close."""
    longest = max((len(run) for run in re.findall(r"`+", text)), default=0)
    ticks = "`" * max(3, longest + 1)
    return f"{ticks}text\n{text}\n{ticks}"
