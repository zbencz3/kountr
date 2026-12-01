#!/usr/bin/env python3
"""Print the identifier of one available simulator, chosen by device name and runtime.

    python3 scripts/find_simulator.py "iPhone 17" iOS-26-5

Asks `xcrun simctl` (waiting for the simulator service if it is still starting) instead of leaving the
lookup to xcodebuild, which gives up at once on a fresh CI runner.
"""
from __future__ import annotations

import json
import subprocess
import sys
import time


class NotFound(Exception):
    """The simulator service answered, and the device is not there. Waiting will not help."""


class NotReady(Exception):
    """The simulator service failed or listed no devices at all. It may still be starting."""


def choose(listing: dict, name: str, runtime: str) -> str:
    """The UDID of the device called `name` on the runtime whose identifier ends with `runtime`."""
    runtimes = listing.get("devices", {})
    if not any(runtimes.values()):
        raise NotReady("simctl listed no simulators at all")
    matching = [key for key in runtimes if key.endswith("." + runtime)]
    for key in matching:
        for device in runtimes[key]:
            if device.get("name") == name and device.get("isAvailable", False):
                return device["udid"]
    installed = sorted(key.rsplit(".", 1)[-1] for key, devices in runtimes.items() if devices)
    names = sorted({d.get("name", "") for key in matching for d in runtimes[key]})
    raise NotFound(
        f"no available simulator named {name!r} on runtime {runtime}. "
        f"Runtimes with devices: {', '.join(installed) or 'none'}. "
        f"Devices on {runtime}: {', '.join(names) or 'none'}."
    )


def list_devices() -> dict:
    result = subprocess.run(
        ["xcrun", "simctl", "list", "devices", "available", "--json"], capture_output=True, text=True, check=False
    )
    if result.returncode != 0:
        raise NotReady(f"simctl failed: {result.stderr.strip()}")
    return json.loads(result.stdout)


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print(__doc__, file=sys.stderr)
        return 2
    name, runtime = argv
    waits = [5, 10, 20, 30, 45]  # seconds between attempts while the simulator service starts
    while True:
        try:
            print(choose(list_devices(), name, runtime))
            return 0
        except NotFound as error:
            print(f"::error::{error}", file=sys.stderr)
            return 1
        except NotReady as error:
            if not waits:
                print(f"::error::{error}", file=sys.stderr)
                return 1
            time.sleep(waits.pop(0))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
