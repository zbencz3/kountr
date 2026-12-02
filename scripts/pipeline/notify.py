#!/usr/bin/env python3
"""Tell the owner on Telegram what the pipeline is doing or waiting for.

    python3 scripts/pipeline/notify.py release --tag v1.0-build26120201 --state waiting --run-url URL

Messages are plain text built here from fixed sentences and a few values the pipeline computed itself
(a tag, a number, a link). Nothing a stranger wrote is ever sent: no issue text, no pull request text.
GitHub stays the record and the place where decisions are made; a message only says where to look.

Credentials come from the environment and are never printed:
    TELEGRAM_BOT_TOKEN   the bot's token
    TELEGRAM_CHAT_ID     the chat to write to

When either is missing the command says so and exits 0: the pipeline works the same without Telegram.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request

API = "https://api.telegram.org"
TAG = re.compile(r"^v\d+(\.\d+){1,2}-build\d{8}$")
URL = re.compile(r"^https://github\.com/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+/[A-Za-z0-9_./#?=&-]*$")

RELEASE = {
    "internal": "{tag} is on TestFlight for internal testers.",
    "waiting": "{tag} is on TestFlight for internal testers.\nThe external release is waiting for your approval.",
    "external": "{tag} was approved and offered to external testers.",
    "failed": "The release of {tag} stopped. Nothing was retried. An issue has the details.",
}
AGENT = {
    "ready": "Issue #{issue} was triaged and is ready for your decision (label agent:go to start the agent).",
    "pr": "The agent opened a pull request for issue #{issue}. It needs your review.",
    "needs-human": "Issue #{issue} was handed back to a person.",
}


class NotifyError(Exception):
    """The message could not be built or sent. The text never contains the token."""


def release_message(state: str, tag: str, run_url: str) -> str:
    if state not in RELEASE:
        raise NotifyError(f"unknown release state {state!r}")
    if not TAG.fullmatch(tag):
        raise NotifyError(f"not a release tag: {tag!r}")
    return f"Kountr release\n{RELEASE[state].format(tag=tag)}\n{checked_url(run_url)}"


def agent_message(state: str, issue: str, url: str) -> str:
    if state not in AGENT:
        raise NotifyError(f"unknown agent state {state!r}")
    if not re.fullmatch(r"\d{1,7}", str(issue)):
        raise NotifyError(f"not an issue number: {issue!r}")
    return f"Kountr pipeline\n{AGENT[state].format(issue=issue)}\n{checked_url(url)}"


def checked_url(url: str) -> str:
    """Only links into GitHub are sent, so a message can never point anywhere else."""
    if not URL.fullmatch(url):
        raise NotifyError(f"not a GitHub link: {url!r}")
    return url


def redact(text: str, token: str) -> str:
    return text.replace(token, "<token>") if token else text


def send(text: str, token: str, chat_id: str, opener=urllib.request.urlopen) -> None:
    """One attempt. A failure is reported with Telegram's own description, without the token."""
    body = urllib.parse.urlencode({"chat_id": chat_id, "text": text, "disable_web_page_preview": "true"}).encode()
    request = urllib.request.Request(f"{API}/bot{token}/sendMessage", data=body, method="POST")
    try:
        with opener(request, timeout=30) as response:
            answer = json.loads(response.read())
    except urllib.error.HTTPError as error:
        raise NotifyError(redact(f"Telegram answered HTTP {error.code}: {error.read().decode(errors='replace')}", token)) from None
    except (OSError, ValueError) as error:
        raise NotifyError(redact(f"Telegram could not be reached: {error}", token)) from None
    if not answer.get("ok"):
        raise NotifyError(redact(f"Telegram refused the message: {answer.get('description', answer)}", token))


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    release = commands.add_parser("release")
    release.add_argument("--state", required=True, choices=sorted(RELEASE))
    release.add_argument("--tag", required=True)
    release.add_argument("--run-url", required=True)
    agent = commands.add_parser("agent")
    agent.add_argument("--state", required=True, choices=sorted(AGENT))
    agent.add_argument("--issue", required=True)
    agent.add_argument("--url", required=True)
    args = parser.parse_args(argv)
    token, chat_id = os.environ.get("TELEGRAM_BOT_TOKEN", ""), os.environ.get("TELEGRAM_CHAT_ID", "")
    try:
        text = release_message(args.state, args.tag, args.run_url) if args.command == "release" else agent_message(args.state, args.issue, args.url)
        if not token or not chat_id:
            print("Telegram is not configured (TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID); nothing sent.")
            return 0
        send(text, token, chat_id)
    except NotifyError as error:
        # A notification that fails must not fail the pipeline: GitHub already holds the same information.
        print(f"::warning::{error}")
        return 0
    print("Sent.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
