#!/usr/bin/env python3
"""Count the pixels that differ between before and after screenshots.

    python3 scripts/pipeline/screen_diff.py --before DIR --after DIR --out diff.json

Two captures of the same screen are never byte-identical: the simulator renders a few edge pixels
differently from run to run. The first agent pull request said "3 of 3 screens look different" for a
one-line text change; the settings screen differed by 6 pixels out of 3 million. So the pictures are
compared pixel by pixel here, and screens.py applies a tolerance.

This runs in the job that builds and runs the agent's code, which holds no secret: the pictures are
untrusted files, and this is the only place they are decoded (by macOS's own `sips`). The job that
publishes the pull request never decodes a picture; it reads the numbers written here and checks
that they are numbers.
"""
from __future__ import annotations

import argparse
import json
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import screens  # noqa: E402


def read_bmp(data: bytes) -> tuple[int, int, int, list[bytes]]:
    """Width, height, bytes per pixel and the rows (top first) of an uncompressed BMP."""
    if data[:2] != b"BM" or len(data) < 54:
        raise ValueError("not a BMP file")
    offset, = struct.unpack_from("<I", data, 10)
    width, height, _planes, bits, compression = struct.unpack_from("<iiHHI", data, 18)
    if compression not in (0, 3) or bits not in (24, 32) or width <= 0 or height == 0:
        raise ValueError("unsupported BMP")
    size = bits // 8
    stride = (width * size + 3) & ~3
    rows = [data[offset + index * stride: offset + index * stride + width * size] for index in range(abs(height))]
    if len(rows[-1]) != width * size:
        raise ValueError("the BMP is shorter than its header says")
    if height > 0:  # stored bottom row first
        rows.reverse()
    return width, abs(height), size, rows


def count_differences(before: bytes, after: bytes) -> dict:
    """{"pixels": how many differ, "total": how many there are}. Different sizes count as all different."""
    width, height, size, old = read_bmp(before)
    new_width, new_height, new_size, new = read_bmp(after)
    total = new_width * new_height
    if (width, height, size) != (new_width, new_height, new_size):
        return {"pixels": total, "total": total}
    pixels = 0
    for old_row, new_row in zip(old, new):
        if old_row != new_row:  # most rows are identical, so only the others are walked pixel by pixel
            pixels += sum(1 for at in range(0, len(new_row), size) if old_row[at:at + size] != new_row[at:at + size])
    return {"pixels": pixels, "total": total}


def to_bmp(picture: Path, folder: Path) -> bytes:
    target = folder / (picture.stem + ".bmp")
    subprocess.run(["sips", "-s", "format", "bmp", str(picture), "--out", str(target)], check=True, capture_output=True, timeout=60)
    return target.read_bytes()


def compare(before: Path, after: Path) -> dict:
    old, new = screens.pictures(before), screens.pictures(after)
    result = {}
    for name in sorted(set(old) & set(new)):
        try:
            with tempfile.TemporaryDirectory() as left, tempfile.TemporaryDirectory() as right:
                result[name[:-4]] = count_differences(to_bmp(old[name], Path(left)), to_bmp(new[name], Path(right)))
        except (OSError, ValueError, subprocess.SubprocessError) as error:
            print(f"::warning::could not compare {name}: {error}")
    return result


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--before", type=Path, required=True)
    parser.add_argument("--after", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    result = compare(args.before, args.after)
    args.out.write_text(json.dumps(result, indent=2) + "\n")
    for name, numbers in result.items():
        print(f"{name}: {numbers['pixels']} of {numbers['total']} pixels differ")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
