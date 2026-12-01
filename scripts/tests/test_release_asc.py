import base64
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "release"))
import asc  # noqa: E402


def build(state="VALID", build_id="B1"):
    return {"id": build_id, "type": "builds", "attributes": {"version": "26120101", "processingState": state}}


class FakeTransport:
    """Answers calls from a list of (method, path fragment, status, body) and records what was sent."""

    def __init__(self, answers):
        self.answers = list(answers)
        self.calls = []

    def __call__(self, method, url, headers, body):
        self.calls.append((method, url, json.loads(body) if body else None))
        for index, (wanted_method, fragment, status, answer) in enumerate(self.answers):
            if wanted_method == method and fragment in url:
                del self.answers[index]
                return status, json.dumps(answer).encode() if answer is not None else b""
        raise AssertionError(f"unexpected call: {method} {url}")


def client(answers):
    transport = FakeTransport(answers)
    return asc.Client(lambda: "token", "APP", transport), transport


class TokenTests(unittest.TestCase):
    def test_der_signatures_become_64_raw_bytes(self):
        r, s = 1, (1 << 255) + 5
        r_bytes, s_bytes = b"\x01", b"\x00" + s.to_bytes(32, "big")
        body = b"\x02" + bytes([len(r_bytes)]) + r_bytes + b"\x02" + bytes([len(s_bytes)]) + s_bytes
        raw = asc.der_to_raw(b"\x30" + bytes([len(body)]) + body)
        self.assertEqual(raw, r.to_bytes(32, "big") + s.to_bytes(32, "big"))

    def test_garbage_from_openssl_is_an_error(self):
        for garbage in (b"", b"not a signature", b"\x30\x06\x02\x01\x01\x02", b"\x30\x44\x02\x20"):
            with self.assertRaises(asc.AscError):
                asc.der_to_raw(garbage)

    @unittest.skipUnless(shutil.which("openssl"), "openssl not installed")
    def test_a_token_signed_with_openssl_verifies_against_the_public_key(self):
        with tempfile.TemporaryDirectory() as directory:
            key, public = Path(directory) / "key.p8", Path(directory) / "public.pem"
            subprocess.run(["openssl", "ecparam", "-name", "prime256v1", "-genkey", "-noout", "-out", str(key)],
                           check=True, capture_output=True)
            subprocess.run(["openssl", "ec", "-in", str(key), "-pubout", "-out", str(public)], check=True, capture_output=True)
            token = asc.make_token("KEYID", "ISSUER", str(key), 1_800_000_000, asc.sign_with_openssl)

            header, payload, signature = token.split(".")
            pad = lambda text: text + "=" * (-len(text) % 4)  # noqa: E731
            self.assertEqual(json.loads(base64.urlsafe_b64decode(pad(header))), {"alg": "ES256", "kid": "KEYID", "typ": "JWT"})
            claims = json.loads(base64.urlsafe_b64decode(pad(payload)))
            self.assertEqual(claims["aud"], "appstoreconnect-v1")
            self.assertEqual(claims["exp"] - claims["iat"], asc.TOKEN_LIFETIME)

            raw = base64.urlsafe_b64decode(pad(signature))
            self.assertEqual(len(raw), 64)
            integer = lambda b: b"\x02" + bytes([len(b)]) + b  # noqa: E731
            positive = lambda b: (b"\x00" + b.lstrip(b"\x00")) if b.lstrip(b"\x00")[:1] >= b"\x80" else (b.lstrip(b"\x00") or b"\x00")  # noqa: E731
            body = integer(positive(raw[:32])) + integer(positive(raw[32:]))
            der = Path(directory) / "sig.der"
            der.write_bytes(b"\x30" + bytes([len(body)]) + body)
            verified = subprocess.run(
                ["openssl", "dgst", "-sha256", "-verify", str(public), "-signature", str(der)],
                input=f"{header}.{payload}".encode(), capture_output=True, check=False,
            )
            self.assertEqual(verified.returncode, 0, verified.stdout + verified.stderr)

    def test_a_missing_key_file_reports_openssl_s_reason(self):
        with self.assertRaises(asc.AscError) as raised:
            asc.sign_with_openssl("/nonexistent/key.p8", b"x")
        self.assertIn("openssl could not sign", str(raised.exception))


class ErrorTests(unittest.TestCase):
    def test_apple_s_error_is_shown_in_full(self):
        detail = "Cannot create new type cloudkit.share in production schema " + "x" * 300
        body = json.dumps({"errors": [{"status": "409", "code": "ENTITY_ERROR.ATTRIBUTE.REQUIRED", "title": "Required", "detail": detail}]}).encode()
        message = asc.describe_error(409, body)
        self.assertIn("ENTITY_ERROR.ATTRIBUTE.REQUIRED", message)
        self.assertIn(detail, message)

    def test_the_detail_survives_the_client_s_wrapping(self):
        api, _ = client([("GET", "/v1/builds", 403, {"errors": [{"status": "403", "code": "FORBIDDEN_ERROR", "title": "Forbidden", "detail": "This key cannot read builds."}]})])
        with self.assertRaises(asc.AscError) as raised:
            api.find_build("26120101")
        self.assertIn("FORBIDDEN_ERROR", str(raised.exception))
        self.assertIn("This key cannot read builds.", str(raised.exception))

    def test_source_and_meta_are_part_of_the_error(self):
        body = json.dumps({"errors": [{"status": "409", "code": "STATE_ERROR", "title": "t", "detail": "d",
                                       "source": {"pointer": "/data/attributes/whatsNew"},
                                       "meta": {"associatedErrors": {"x": [{"code": "REAL_CAUSE"}]}}}]}).encode()
        message = asc.describe_error(409, body)
        self.assertIn("REAL_CAUSE", message)
        self.assertIn("/data/attributes/whatsNew", message)

    def test_a_non_json_error_body_is_kept(self):
        self.assertEqual(asc.describe_error(502, b"Bad Gateway"), "HTTP 502: Bad Gateway")


class BuildTests(unittest.TestCase):
    def test_a_new_build_number_passes(self):
        api, transport = client([("GET", "/v1/builds", 200, {"data": []})])
        api.assert_new_build("26120101")
        self.assertIn("filter%5Bversion%5D=26120101", transport.calls[0][1])
        self.assertIn("filter%5Bapp%5D=APP", transport.calls[0][1])

    def test_an_existing_build_number_stops_the_upload(self):
        api, _ = client([("GET", "/v1/builds", 200, {"data": [build()]})])
        with self.assertRaises(asc.AscError) as raised:
            api.assert_new_build("26120101")
        self.assertIn("never uploaded twice", str(raised.exception))

    def test_waiting_ends_when_the_build_is_valid(self):
        api, _ = client([
            ("GET", "/v1/builds", 200, {"data": []}),
            ("GET", "/v1/builds", 200, {"data": [build("PROCESSING")]}),
            ("GET", "/v1/builds", 200, {"data": [build("VALID")]}),
        ])
        naps = []
        self.assertEqual(api.wait_for_build("26120101", timeout=300, interval=30, sleep=naps.append), "B1")
        self.assertEqual(naps, [30, 30])

    def test_a_build_apple_rejects_fails_at_once(self):
        api, _ = client([("GET", "/v1/builds", 200, {"data": [build("INVALID")]})])
        with self.assertRaises(asc.AscError) as raised:
            api.wait_for_build("26120101", timeout=300, interval=30, sleep=lambda _: None)
        self.assertIn("INVALID", str(raised.exception))

    def test_waiting_continues_through_an_outage(self):
        down = {"errors": [{"status": "503", "code": "SERVICE_UNAVAILABLE", "title": "Down", "detail": "Try later"}]}
        api, _ = client([
            ("GET", "/v1/builds", 503, down),
            ("GET", "/v1/builds", 429, {"errors": [{"status": "429", "code": "RATE_LIMIT_EXCEEDED", "title": "Slow down", "detail": ""}]}),
            ("GET", "/v1/builds", 200, {"data": [build("VALID")]}),
        ])
        self.assertEqual(api.wait_for_build("26120101", timeout=300, interval=30, sleep=lambda _: None), "B1")

    def test_an_outage_that_outlasts_the_timeout_is_named(self):
        down = {"errors": [{"status": "503", "code": "SERVICE_UNAVAILABLE", "title": "Down", "detail": "Try later"}]}
        api, _ = client([("GET", "/v1/builds", 503, down)] * 3)
        with self.assertRaises(asc.AscError) as raised:
            api.wait_for_build("26120101", timeout=60, interval=30, sleep=lambda _: None)
        self.assertIn("SERVICE_UNAVAILABLE", str(raised.exception))

    def test_a_refused_read_while_waiting_stops_at_once(self):
        denied = {"errors": [{"status": "403", "code": "FORBIDDEN_ERROR", "title": "Forbidden", "detail": "No access"}]}
        api, transport = client([("GET", "/v1/builds", 403, denied)])
        with self.assertRaises(asc.AscError):
            api.wait_for_build("26120101", timeout=300, interval=30, sleep=lambda _: None)
        self.assertEqual(len(transport.calls), 1)

    def test_an_outage_stops_a_write(self):
        api, _ = client([("GET", "/v1/builds", 503, None)])
        with self.assertRaises(asc.AscUnavailable):
            api.assert_new_build("26120101")

    def test_waiting_gives_up_after_the_timeout(self):
        api, _ = client([("GET", "/v1/builds", 200, {"data": [build("PROCESSING")]})] * 3)
        with self.assertRaises(asc.AscError) as raised:
            api.wait_for_build("26120101", timeout=60, interval=30, sleep=lambda _: None)
        self.assertIn("PROCESSING", str(raised.exception))


class NotesTests(unittest.TestCase):
    def test_notes_are_created_when_the_build_has_none(self):
        api, transport = client([
            ("GET", "/v1/builds?", 200, {"data": [build()]}),
            ("GET", "/betaBuildLocalizations", 200, {"data": []}),
            ("POST", "/v1/betaBuildLocalizations", 201, {"data": {}}),
        ])
        self.assertEqual(api.set_notes("26120101", "Try the chart."), "created")
        sent = transport.calls[-1][2]["data"]
        self.assertEqual(sent["attributes"], {"locale": "en-US", "whatsNew": "Try the chart."})
        self.assertEqual(sent["relationships"]["build"]["data"]["id"], "B1")

    def test_existing_notes_are_updated_in_place(self):
        api, transport = client([
            ("GET", "/v1/builds?", 200, {"data": [build()]}),
            ("GET", "/betaBuildLocalizations", 200, {"data": [{"id": "L1", "attributes": {"locale": "en-US"}}]}),
            ("PATCH", "/v1/betaBuildLocalizations/L1", 200, {"data": {}}),
        ])
        self.assertEqual(api.set_notes("26120101", "Try the chart."), "updated")
        self.assertEqual(transport.calls[-1][2]["data"]["attributes"], {"whatsNew": "Try the chart."})

    def test_notes_for_a_missing_build_fail(self):
        api, _ = client([("GET", "/v1/builds?", 200, {"data": []})])
        with self.assertRaises(asc.AscError):
            api.set_notes("26120101", "x")


class GroupTests(unittest.TestCase):
    GROUP = {"id": "G1", "attributes": {"name": "External Testers", "isInternalGroup": False}}

    def answers(self, state):
        return [
            ("GET", "/v1/builds?", 200, {"data": [build()]}),
            ("GET", "/v1/betaGroups", 200, {"data": [self.GROUP]}),
            ("POST", "/v1/betaGroups/G1/relationships/builds", 204, None),
            ("GET", "/buildBetaDetail", 200, {"data": {"attributes": {"externalBuildState": state}}}),
            ("POST", "/v1/betaAppReviewSubmissions", 201, {"data": {}}),
        ]

    def test_an_external_group_gets_the_build_and_a_review_submission(self):
        api, transport = client(self.answers("READY_FOR_BETA_SUBMISSION"))
        self.assertEqual(api.add_to_group("26120101", "External Testers", True), "added and submitted for beta review")
        self.assertEqual(transport.calls[2][2], {"data": [{"type": "builds", "id": "B1"}]})
        self.assertEqual(transport.calls[-1][2]["data"]["relationships"]["build"]["data"]["id"], "B1")

    def test_no_review_is_submitted_when_apple_does_not_ask_for_one(self):
        api, transport = client(self.answers("BETA_APPROVED"))
        self.assertIn("BETA_APPROVED", api.add_to_group("26120101", "External Testers", True))
        self.assertNotIn("POST", [call[0] for call in transport.calls[3:]])

    def test_a_build_that_cannot_reach_external_testers_fails(self):
        for state in ("BETA_REJECTED", "MISSING_EXPORT_COMPLIANCE", "PROCESSING_EXCEPTION", "EXPIRED", "UNKNOWN"):
            api, transport = client(self.answers(state))
            with self.assertRaises(asc.AscError) as raised:
                api.add_to_group("26120101", "External Testers", True)
            self.assertIn(state, str(raised.exception))
            self.assertNotIn("betaAppReviewSubmissions", transport.calls[-1][1])

    def test_the_group_name_must_match_exactly_one_group(self):
        other = {"id": "G2", "attributes": {"name": "External Testers 2", "isInternalGroup": False}}
        api, _ = client([("GET", "/v1/builds?", 200, {"data": [build()]}), ("GET", "/v1/betaGroups", 200, {"data": [other]})])
        with self.assertRaises(asc.AscError) as raised:
            api.add_to_group("26120101", "External Testers", True)
        self.assertIn("found 0", str(raised.exception))


class CommandTests(unittest.TestCase):
    def test_a_failed_call_makes_the_command_exit_1(self):
        import contextlib
        import io
        import os
        from unittest import mock

        output = io.StringIO()
        with mock.patch.dict(os.environ, {}, clear=True), contextlib.redirect_stdout(output):
            code = asc.main(["assert-new-build", "--build", "26120101"])
        self.assertEqual(code, 1)
        self.assertIn("::error::missing environment variables", output.getvalue())

    def test_missing_credentials_are_named_and_nothing_is_called(self):
        import os
        from unittest import mock

        with mock.patch.dict(os.environ, {"ASC_KEY_ID": "K"}, clear=True):
            with self.assertRaises(asc.AscError) as raised:
                asc.client_from_environment()
        self.assertIn("ASC_ISSUER_ID", str(raised.exception))
        self.assertNotIn("ASC_KEY_ID,", str(raised.exception))


if __name__ == "__main__":
    unittest.main()
