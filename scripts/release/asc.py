#!/usr/bin/env python3
"""The App Store Connect calls the release workflow makes. Standard library and the openssl CLI only.

    python3 scripts/release/asc.py assert-new-build --build 26120101
    python3 scripts/release/asc.py wait-for-build   --build 26120101
    python3 scripts/release/asc.py set-notes        --build 26120101 --notes-b64 "$NOTES_B64"
    python3 scripts/release/asc.py add-to-group     --build 26120101 --group "External Testers"

Credentials come from the environment and are never printed:
    ASC_KEY_ID, ASC_ISSUER_ID   the API key's identifiers
    ASC_KEY_PATH                path to the .p8 private key
    ASC_APP_ID                  the app's numeric App Store Connect id

An error from Apple is shown in full: status, code, title, detail, source and meta. A failed call stops
the release. The one exception is wait-for-build, which only reads: it keeps polling through a network
error, a 429 or a 5xx until its timeout.
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Callable

API = "https://api.appstoreconnect.apple.com"
LOCALE = "en-US"
TOKEN_LIFETIME = 600


class AscError(Exception):
    """An App Store Connect call failed, or its answer means the release must stop."""


class AscUnavailable(AscError):
    """The API could not be reached or answered 429 or 5xx. Safe to try again for a read."""


# What buildBetaDetail.externalBuildState may be once a build is on its way to external testers.
EXTERNAL_STATES_ON_TRACK = {
    "WAITING_FOR_BETA_REVIEW",
    "IN_BETA_REVIEW",
    "BETA_APPROVED",
    "READY_FOR_BETA_TESTING",
    "IN_BETA_TESTING",
}


def b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def der_to_raw(der: bytes) -> bytes:
    """Convert an ECDSA signature from DER (what openssl writes) to the fixed 64 bytes a JWT needs."""

    def read_length(position: int) -> tuple[int, int]:
        first = der[position]
        if first < 0x80:
            return first, position + 1
        size = first & 0x7F
        return int.from_bytes(der[position + 1 : position + 1 + size], "big"), position + 1 + size

    def read_integer(position: int) -> tuple[int, int]:
        if der[position] != 0x02:
            raise AscError("unexpected signature format from openssl")
        length, position = read_length(position + 1)
        return int.from_bytes(der[position : position + length], "big"), position + length

    try:
        if der[0] != 0x30:
            raise AscError("unexpected signature format from openssl")
        _, position = read_length(1)
        r, position = read_integer(position)
        s, _ = read_integer(position)
        return r.to_bytes(32, "big") + s.to_bytes(32, "big")
    except (IndexError, OverflowError) as error:
        raise AscError("unexpected signature format from openssl") from error


def sign_with_openssl(key_path: str, message: bytes) -> bytes:
    result = subprocess.run(
        ["openssl", "dgst", "-sha256", "-sign", key_path], input=message, capture_output=True, check=False
    )
    if result.returncode != 0:
        # openssl's message names the file and the problem, never the key material.
        raise AscError(f"openssl could not sign with the API key: {result.stderr.decode(errors='replace').strip()}")
    return result.stdout


def make_token(key_id: str, issuer_id: str, key_path: str, now: int, sign: Callable[[str, bytes], bytes]) -> str:
    header = {"alg": "ES256", "kid": key_id, "typ": "JWT"}
    payload = {"iss": issuer_id, "iat": now, "exp": now + TOKEN_LIFETIME, "aud": "appstoreconnect-v1"}
    signing_input = f"{b64url(json.dumps(header).encode())}.{b64url(json.dumps(payload).encode())}"
    return f"{signing_input}.{b64url(der_to_raw(sign(key_path, signing_input.encode())))}"


def describe_error(status: int, body: bytes) -> str:
    """Apple's own words, in full. A shortened error hides the half that names the problem."""
    try:
        errors = json.loads(body).get("errors", [])
    except (ValueError, AttributeError):
        errors = []
    if not errors:
        return f"HTTP {status}: {body.decode(errors='replace')}"
    described = []
    for e in errors:
        text = f"HTTP {e.get('status', status)} {e.get('code', '')}: {e.get('title', '')} - {e.get('detail', '')}"
        # A 409 often names the real cause only in source or meta (for example meta.associatedErrors).
        extra = {key: e[key] for key in ("source", "meta") if e.get(key)}
        if extra:
            text += f" {json.dumps(extra, sort_keys=True)}"
        described.append(text)
    return "; ".join(described)


class Client:
    """A thin JSON client. `transport` is replaceable so the calls can be tested without the network."""

    def __init__(self, token: Callable[[], str], app_id: str, transport: Callable[..., tuple[int, bytes]] | None = None):
        self._token = token
        self.app_id = app_id
        self._transport = transport or self._http

    @staticmethod
    def _http(method: str, url: str, headers: dict[str, str], body: bytes | None) -> tuple[int, bytes]:
        request = urllib.request.Request(url, data=body, method=method, headers=headers)
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                return response.status, response.read()
        except urllib.error.HTTPError as error:
            return error.code, error.read()
        except OSError as error:  # URLError, timeouts, connection resets
            raise AscUnavailable(f"{method} {url.split('?')[0]} could not be reached: {error}") from error

    def call(self, method: str, path: str, query: dict[str, str] | None = None, payload: Any = None) -> tuple[int, Any]:
        url = f"{API}{path}"
        if query:
            url += "?" + urllib.parse.urlencode(query)
        headers = {"Authorization": f"Bearer {self._token()}", "Accept": "application/json"}
        body = None
        if payload is not None:
            headers["Content-Type"] = "application/json"
            body = json.dumps(payload).encode()
        status, raw = self._transport(method, url, headers, body)
        if status == 429 or status >= 500:
            raise AscUnavailable(f"{method} {path} failed: {describe_error(status, raw)}")
        if status >= 400:
            raise AscError(f"{method} {path} failed: {describe_error(status, raw)}")
        return status, (json.loads(raw) if raw else None)

    # --- builds -------------------------------------------------------------------------------

    def find_build(self, build: str) -> dict[str, Any] | None:
        _, answer = self.call(
            "GET",
            "/v1/builds",
            {
                "filter[app]": self.app_id,
                "filter[version]": build,
                "fields[builds]": "version,processingState,expired,uploadedDate",
                "limit": "5",
            },
        )
        data = answer.get("data", [])
        return data[0] if data else None

    def assert_new_build(self, build: str) -> None:
        """Stop before uploading a build number that App Store Connect already has."""
        existing = self.find_build(build)
        if existing:
            state = existing["attributes"].get("processingState")
            raise AscError(
                f"build {build} already exists in App Store Connect (state {state}). "
                "Nothing was uploaded. A build number is never uploaded twice."
            )

    def wait_for_build(self, build: str, timeout: int, interval: int, sleep: Callable[[float], None] = time.sleep) -> str:
        """Wait until Apple has processed the build. Returns its id."""
        waited = 0
        state = "not visible yet"
        while True:
            try:
                found = self.find_build(build)
            except AscUnavailable as error:
                found, state = None, str(error)
            if found:
                state = found["attributes"].get("processingState", "UNKNOWN")
                if state == "VALID":
                    return found["id"]
                if state in ("FAILED", "INVALID"):
                    raise AscError(f"Apple rejected build {build} during processing (state {state}). Check the email from App Store Connect.")
            if waited >= timeout:
                raise AscError(f"build {build} was not processed within {timeout} seconds (last state: {state}).")
            sleep(interval)
            waited += interval

    def require_build(self, build: str) -> str:
        found = self.find_build(build)
        if not found:
            raise AscError(f"build {build} was not found in App Store Connect.")
        return found["id"]

    # --- tester notes -------------------------------------------------------------------------

    def set_notes(self, build: str, notes: str) -> str:
        """Set "What to Test" for the build. Returns "created" or "updated"."""
        build_id = self.require_build(build)
        _, answer = self.call("GET", f"/v1/builds/{build_id}/betaBuildLocalizations", {"limit": "50"})
        current = next((l for l in answer.get("data", []) if l["attributes"].get("locale") == LOCALE), None)
        if current:
            self.call(
                "PATCH",
                f"/v1/betaBuildLocalizations/{current['id']}",
                payload={"data": {"type": "betaBuildLocalizations", "id": current["id"], "attributes": {"whatsNew": notes}}},
            )
            return "updated"
        self.call(
            "POST",
            "/v1/betaBuildLocalizations",
            payload={
                "data": {
                    "type": "betaBuildLocalizations",
                    "attributes": {"locale": LOCALE, "whatsNew": notes},
                    "relationships": {"build": {"data": {"type": "builds", "id": build_id}}},
                }
            },
        )
        return "created"

    # --- tester groups ------------------------------------------------------------------------

    def find_group(self, name: str) -> dict[str, Any]:
        _, answer = self.call(
            "GET",
            "/v1/betaGroups",
            {"filter[app]": self.app_id, "filter[name]": name, "fields[betaGroups]": "name,isInternalGroup", "limit": "10"},
        )
        exact = [g for g in answer.get("data", []) if g["attributes"].get("name") == name]
        if len(exact) != 1:
            raise AscError(f"expected exactly one TestFlight group named {name!r}, found {len(exact)}.")
        return exact[0]

    def add_to_group(self, build: str, group_name: str, submit_for_review: bool) -> str:
        """Give a tester group access to the build. External groups also need Apple's beta review."""
        build_id = self.require_build(build)
        group = self.find_group(group_name)
        self.call(
            "POST",
            f"/v1/betaGroups/{group['id']}/relationships/builds",
            payload={"data": [{"type": "builds", "id": build_id}]},
        )
        if group["attributes"].get("isInternalGroup") or not submit_for_review:
            return "added"
        _, answer = self.call(
            "GET", f"/v1/builds/{build_id}/buildBetaDetail", {"fields[buildBetaDetails]": "externalBuildState"}
        )
        state = (answer or {}).get("data", {}).get("attributes", {}).get("externalBuildState", "UNKNOWN")
        if state in EXTERNAL_STATES_ON_TRACK:
            # Later builds of an approved version often need no new review; Apple decides.
            return f"added (no review needed: external state is {state})"
        if state != "READY_FOR_BETA_SUBMISSION":
            raise AscError(
                f"build {build} was added to {group_name!r} but cannot go to external testers: "
                f"its external state is {state}. Check the build in App Store Connect."
            )
        self.call(
            "POST",
            "/v1/betaAppReviewSubmissions",
            payload={
                "data": {
                    "type": "betaAppReviewSubmissions",
                    "relationships": {"build": {"data": {"type": "builds", "id": build_id}}},
                }
            },
        )
        return "added and submitted for beta review"


def client_from_environment() -> Client:
    missing = [name for name in ("ASC_KEY_ID", "ASC_ISSUER_ID", "ASC_KEY_PATH", "ASC_APP_ID") if not os.environ.get(name)]
    if missing:
        raise AscError(f"missing environment variables: {', '.join(missing)}")
    env = os.environ

    def token() -> str:
        return make_token(env["ASC_KEY_ID"], env["ASC_ISSUER_ID"], env["ASC_KEY_PATH"], int(time.time()), sign_with_openssl)

    return Client(token, env["ASC_APP_ID"])


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("assert-new-build", "wait-for-build", "set-notes", "add-to-group"):
        command = commands.add_parser(name)
        command.add_argument("--build", required=True)
        if name == "wait-for-build":
            command.add_argument("--timeout", type=int, default=1800)
            command.add_argument("--interval", type=int, default=30)
        if name == "set-notes":
            command.add_argument("--notes-b64", required=True)
        if name == "add-to-group":
            command.add_argument("--group", required=True)
            command.add_argument("--no-review", action="store_true", help="do not submit for beta review")
    args = parser.parse_args(argv)
    try:
        client = client_from_environment()
        if args.command == "assert-new-build":
            client.assert_new_build(args.build)
            print(f"Build {args.build} is not in App Store Connect yet.")
        elif args.command == "wait-for-build":
            client.wait_for_build(args.build, args.timeout, args.interval)
            print(f"Build {args.build} is processed.")
        elif args.command == "set-notes":
            notes = base64.b64decode(args.notes_b64).decode()
            print(f"Tester notes {client.set_notes(args.build, notes)} for build {args.build}.")
        elif args.command == "add-to-group":
            print(f"Build {args.build}: {client.add_to_group(args.build, args.group, not args.no_review)} ({args.group}).")
    except AscError as error:
        print(f"::error::{error}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
