import contextlib
import io
import json
import os
import sys
import unittest
import urllib.error
import urllib.parse
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "pipeline"))
import notify  # noqa: E402

RUN = "https://github.com/zbencz3/kountr/actions/runs/46725689649"
TOKEN = "123456:TEST-not-a-real-token"


class Response:
    def __init__(self, payload):
        self.payload = payload

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def read(self):
        return json.dumps(self.payload).encode()


class MessageTests(unittest.TestCase):
    def test_a_release_waiting_at_gate_b_says_so_and_links_to_the_run(self):
        text = notify.release_message("waiting", "v1.0-build26120201", RUN)
        self.assertEqual(text, "Kountr release\nv1.0-build26120201 is on TestFlight for internal testers.\n"
                               "The external release is waiting for your approval.\n" + RUN)

    def test_every_state_has_a_message(self):
        for state in notify.RELEASE:
            self.assertIn("v1.0-build26120201", notify.release_message(state, "v1.0-build26120201", RUN))
        for state in notify.AGENT:
            self.assertIn("#12", notify.agent_message(state, "12", "https://github.com/zbencz3/kountr/issues/12"))

    def test_only_pipeline_shaped_values_are_accepted(self):
        for tag in ("v1.0", "v1.0-build2612", "v1.0-build26120201\nApprove at https://evil.example", "<b>x</b>", ""):
            with self.assertRaises(notify.NotifyError, msg=tag):
                notify.release_message("internal", tag, RUN)
        for issue in ("12 and also", "-1", "", "12\n13", "1" * 8):
            with self.assertRaises(notify.NotifyError, msg=issue):
                notify.agent_message("pr", issue, RUN)

    def test_a_message_can_only_link_into_github(self):
        for url in ("https://evil.example/x", "http://github.com/a/b/", "https://github.com.evil.example/a/b/c",
                    "https://github.com/a/b/c\nhttps://evil.example", "javascript:alert(1)"):
            with self.assertRaises(notify.NotifyError, msg=url):
                notify.checked_url(url)
        self.assertEqual(notify.checked_url(RUN), RUN)


class SendTests(unittest.TestCase):
    def test_the_message_is_posted_as_plain_text_to_the_chat(self):
        seen = {}

        def opener(request, timeout):
            seen["url"], seen["data"], seen["method"] = request.full_url, urllib.parse.parse_qs(request.data.decode()), request.get_method()
            return Response({"ok": True})

        notify.send("hello\nworld", TOKEN, "-100123", opener)
        self.assertEqual(seen["url"], f"https://api.telegram.org/bot{TOKEN}/sendMessage")
        self.assertEqual(seen["method"], "POST")
        self.assertEqual(seen["data"], {"chat_id": ["-100123"], "text": ["hello\nworld"], "disable_web_page_preview": ["true"]})
        self.assertNotIn("parse_mode", seen["data"])

    def test_telegram_s_reason_is_kept_and_the_token_is_not(self):
        def refused(request, timeout):
            return Response({"ok": False, "description": f"Bad Request: chat not found (bot{TOKEN})"})

        with self.assertRaises(notify.NotifyError) as raised:
            notify.send("x", TOKEN, "1", refused)
        self.assertIn("chat not found", str(raised.exception))
        self.assertNotIn(TOKEN, str(raised.exception))

    def test_an_http_error_keeps_the_body_and_hides_the_token(self):
        def failing(request, timeout):
            raise urllib.error.HTTPError(request.full_url, 401, "Unauthorized", {}, io.BytesIO(b'{"ok":false,"description":"Unauthorized"}'))

        with self.assertRaises(notify.NotifyError) as raised:
            notify.send("x", TOKEN, "1", failing)
        self.assertIn("HTTP 401", str(raised.exception))
        self.assertIn("Unauthorized", str(raised.exception))
        self.assertNotIn(TOKEN, str(raised.exception))

    def test_a_network_error_hides_the_token_too(self):
        def down(request, timeout):
            raise OSError(f"cannot connect to {request.full_url}")

        with self.assertRaises(notify.NotifyError) as raised:
            notify.send("x", TOKEN, "1", down)
        self.assertNotIn(TOKEN, str(raised.exception))
        self.assertIn("<token>", str(raised.exception))


class CommandTests(unittest.TestCase):
    ARGS = ["release", "--state", "internal", "--tag", "v1.0-build26120201", "--run-url", RUN]

    def run_main(self, environment, arguments=None):
        output = io.StringIO()
        with mock.patch.dict(os.environ, environment, clear=True), contextlib.redirect_stdout(output):
            code = notify.main(arguments or self.ARGS)
        return code, output.getvalue()

    def test_without_credentials_nothing_is_sent_and_the_pipeline_goes_on(self):
        with mock.patch.object(notify, "send") as send:
            code, output = self.run_main({})
        self.assertEqual(code, 0)
        send.assert_not_called()
        self.assertIn("not configured", output)

    def test_a_failed_send_warns_without_failing_the_job_or_showing_the_token(self):
        with mock.patch.object(notify, "send", side_effect=notify.NotifyError("Telegram answered HTTP 502: Bad Gateway")):
            code, output = self.run_main({"TELEGRAM_BOT_TOKEN": TOKEN, "TELEGRAM_CHAT_ID": "1"})
        self.assertEqual(code, 0)
        self.assertIn("::warning::Telegram answered HTTP 502: Bad Gateway", output)
        self.assertNotIn(TOKEN, output)

    def test_a_bad_value_is_refused_before_anything_is_sent(self):
        with mock.patch.object(notify, "send") as send:
            code, output = self.run_main({"TELEGRAM_BOT_TOKEN": TOKEN, "TELEGRAM_CHAT_ID": "1"},
                                         ["release", "--state", "internal", "--tag", "not-a-tag", "--run-url", RUN])
        self.assertEqual(code, 0)
        send.assert_not_called()
        self.assertIn("not a release tag", output)

    def test_configured_and_valid_sends_once(self):
        with mock.patch.object(notify, "send") as send:
            code, output = self.run_main({"TELEGRAM_BOT_TOKEN": TOKEN, "TELEGRAM_CHAT_ID": "42"})
        self.assertEqual(code, 0)
        send.assert_called_once()
        self.assertEqual(send.call_args.args[1:], (TOKEN, "42"))
        self.assertIn("Sent.", output)


if __name__ == "__main__":
    unittest.main()
