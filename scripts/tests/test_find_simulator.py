import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import find_simulator as sim  # noqa: E402

LISTING = {
    "devices": {
        "com.apple.CoreSimulator.SimRuntime.iOS-26-2": [
            {"name": "iPhone 17", "udid": "OLD", "isAvailable": True},
        ],
        "com.apple.CoreSimulator.SimRuntime.iOS-26-5": [
            {"name": "iPhone 17 Pro", "udid": "PRO", "isAvailable": True},
            {"name": "iPhone 17", "udid": "BROKEN", "isAvailable": False},
            {"name": "iPhone 17", "udid": "WANTED", "isAvailable": True},
        ],
        "com.apple.CoreSimulator.SimRuntime.tvOS-26-5": [],
    }
}


class ChooseTests(unittest.TestCase):
    def test_picks_the_named_device_on_the_named_runtime(self):
        self.assertEqual(sim.choose(LISTING, "iPhone 17", "iOS-26-5"), "WANTED")
        self.assertEqual(sim.choose(LISTING, "iPhone 17", "iOS-26-2"), "OLD")

    def test_the_name_must_match_exactly(self):
        self.assertEqual(sim.choose(LISTING, "iPhone 17 Pro", "iOS-26-5"), "PRO")

    def test_a_missing_device_says_what_is_there(self):
        with self.assertRaises(sim.NotFound) as raised:
            sim.choose(LISTING, "iPhone 18", "iOS-26-5")
        message = str(raised.exception)
        self.assertIn("iPhone 17 Pro", message)
        self.assertIn("iOS-26-2", message)

    def test_a_missing_runtime_is_an_error(self):
        with self.assertRaises(sim.NotFound):
            sim.choose(LISTING, "iPhone 17", "iOS-27-0")

    def test_an_empty_listing_means_the_service_is_not_ready(self):
        for listing in ({}, {"devices": {}}, {"devices": {"com.apple.CoreSimulator.SimRuntime.iOS-26-5": []}}):
            with self.assertRaises(sim.NotReady):
                sim.choose(listing, "iPhone 17", "iOS-26-5")

    def test_the_command_fails_at_once_when_the_device_is_missing(self):
        from unittest import mock

        with mock.patch.object(sim, "list_devices", return_value=LISTING), mock.patch.object(sim.time, "sleep") as sleep:
            self.assertEqual(sim.main(["iPhone 18", "iOS-26-5"]), 1)
        sleep.assert_not_called()

    def test_the_command_waits_while_the_service_starts(self):
        from unittest import mock

        answers = [sim.NotReady("starting"), {"devices": {}}, LISTING]
        def listing():
            answer = answers.pop(0)
            if isinstance(answer, Exception):
                raise answer
            return answer
        with mock.patch.object(sim, "list_devices", side_effect=listing), mock.patch.object(sim.time, "sleep") as sleep, \
                mock.patch("builtins.print") as printed:
            self.assertEqual(sim.main(["iPhone 17", "iOS-26-5"]), 0)
        self.assertEqual(sleep.call_count, 2)
        printed.assert_called_once_with("WANTED")

    def test_a_tvos_runtime_is_not_mistaken_for_ios(self):
        with self.assertRaises(sim.NotFound):
            sim.choose(LISTING, "iPhone 17", "OS-26-5")


if __name__ == "__main__":
    unittest.main()
