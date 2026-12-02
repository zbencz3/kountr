#!/bin/bash
# Run the screenshot walk and collect the pictures as PNG files named after their attachment.
#
#   scripts/pipeline/screenshots.sh <output directory> [--repo directory]
#
# Used by a person, and by the pipeline to show a reviewer what a change looks like. It builds and
# runs the app, so the pipeline only calls it in a job that holds no secret.
# Exit status: 0 when the walk passed and at least one screenshot was collected, 1 otherwise.
set -uo pipefail

OUT="${1:?usage: screenshots.sh <output directory> [--repo directory]}"
REPO=""
if [ "${2:-}" = "--repo" ]; then REPO="${3:?--repo needs a directory}"; fi
cd "${REPO:-$(git rev-parse --show-toplevel)}"

DESTINATION="${KOUNTR_DESTINATION:-platform=iOS Simulator,name=iPhone 17}"
WORK="$(mktemp -d -t kountr-shots.XXXXXX)"
mkdir -p "$OUT"

if command -v xcodegen > /dev/null; then xcodegen generate > "$WORK/xcodegen.log" 2>&1 || { tail -n 5 "$WORK/xcodegen.log"; exit 1; }; fi

xcodebuild test -project Kount.xcodeproj -scheme Kount -destination "$DESTINATION" \
  -only-testing:KountUITests/ScreenshotTests -parallel-testing-enabled NO \
  -resultBundlePath "$WORK/shots.xcresult" > "$WORK/xcodebuild.log" 2>&1
status=$?
if [ "$status" -ne 0 ]; then
  echo "The screenshot walk failed:"
  grep -E "error: |XCTAssert|failed" "$WORK/xcodebuild.log" | grep -v -E "CloudKit|CoreData" | head -n 10
fi

# Export whatever was captured, also after a failure: the pictures up to that point help to see why.
xcrun xcresulttool export attachments --path "$WORK/shots.xcresult" --output-path "$WORK/export" > "$WORK/export.log" 2>&1 || true
count=0
if [ -f "$WORK/export/manifest.json" ]; then
  count="$(python3 -I - "$WORK/export" "$OUT" <<'PY'
import json, re, shutil, sys
from pathlib import Path

source, out = Path(sys.argv[1]), Path(sys.argv[2])
copied = 0
for test in json.loads((source / "manifest.json").read_text()):
    for attachment in test.get("attachments", []):
        exported = source / attachment.get("exportedFileName", "")
        # The suggested name is "<attachment name>_<n>_<uuid>.png"; keep only the name the test gave it.
        name = re.sub(r"_\d+_[0-9A-Fa-f-]{36}\.png$", "", attachment.get("suggestedHumanReadableName", ""))
        if exported.is_file() and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,60}", name):
            shutil.copyfile(exported, out / f"{name}.png")
            copied += 1
print(copied)
PY
)"
fi
echo "Collected $count screenshot(s) in $OUT"
rm -rf "$WORK"
[ "$status" -eq 0 ] && [ "$count" -gt 0 ]
