#!/bin/bash
# Build the app and run the unit tests, and say briefly what failed.
#
#   scripts/pipeline/verify.sh [--json out.json] [--repo directory]
#
# Used three ways: by a person, by the agent while it works, and by the pipeline after the agent
# finishes. Output is short on purpose: the agent reads it, and a long log would crowd out the task.
# Exit status: 0 when everything passed, 1 otherwise.
set -uo pipefail

JSON_OUT=""
REPO=""
while [ $# -gt 0 ]; do
  case "$1" in
    --json) JSON_OUT="${2:?--json needs a path}"; shift 2 ;;
    --repo) REPO="${2:?--repo needs a directory}"; shift 2 ;;
    *) echo "unknown argument: $1" >&2; exit 2 ;;
  esac
done

# The pipeline runs this script from an untouched checkout against a second one that holds the agent's
# changes (--repo), so the agent cannot edit the script that judges its work. python3 runs with -I so
# that a file in the checked directory cannot pose as a standard module.
HERE="$(cd "$(dirname "$0")" && pwd)" # this script's own folder, worked out before changing directory
cd "${REPO:-$(git rev-parse --show-toplevel)}"
LOG="$(mktemp -t kountr-verify.XXXXXX)"
DESTINATION="${KOUNTR_DESTINATION:-platform=iOS Simulator,name=iPhone 17}"
checks=()
failed=0

record() { # <name> <passed: true|false> <detail>
  checks+=("{\"name\": \"$1\", \"passed\": $2, \"detail\": $(python3 -I -c 'import json,sys; print(json.dumps(sys.argv[1]))' "$3")}")
  if [ "$2" = "false" ]; then failed=1; fi
}

# 1. The committed project must match project.yml (new files are picked up by regenerating).
if command -v xcodegen > /dev/null; then
  xcodegen generate > "$LOG" 2>&1 && record "Project generated" true "" || record "Project generated" false "$(tail -n 3 "$LOG" | tr '\n' ' ')"
fi

# 2. The What's New entries (one file each) must be well formed before the build embeds them. The
#    checker comes from this script's folder, not from the directory being checked.
if python3 -I "$HERE/whats_new.py" --repo "$PWD" > "$LOG" 2>&1; then
  record "What's New entries" true ""
else
  record "What's New entries" false "$(head -n 3 "$LOG" | tr '\n' ' ')"
fi

# 3. Build and unit tests.
if [ "$failed" -eq 0 ]; then
  # On a runner with no signing identity the two StoreKit purchase tests cannot pass; CI sets this.
  if [ -n "${KOUNTR_SKIP_STOREKIT_PURCHASES:-}" ]; then export TEST_RUNNER_KOUNTR_SKIP_STOREKIT_PURCHASES=1; fi
  # Build first, then test. The build does not need the simulator, so a caller that started booting
  # one beforehand (as the pipeline does) loses no time waiting for it.
  xcodebuild build-for-testing -project Kount.xcodeproj -scheme Kount -destination "$DESTINATION" > "$LOG" 2>&1
  status=$?
  if [ "$status" -eq 0 ]; then
    if [[ "$DESTINATION" =~ id=([0-9A-Fa-f-]{36}) ]]; then
      xcrun simctl bootstatus "${BASH_REMATCH[1]}" -b > /dev/null 2>&1 || true
    fi
    xcodebuild test-without-building -project Kount.xcodeproj -scheme Kount -destination "$DESTINATION" \
      -only-testing:KountTests >> "$LOG" 2>&1
    status=$?
  fi
  summary="$(grep -E "Test run with" "$LOG" | tail -n 1 | sed -E 's/^[^T]*//')"
  if [ "$status" -eq 0 ]; then
    record "Build and unit tests" true "$summary"
  else
    # Compiler errors first, then failed tests; never the whole log.
    detail="$(grep -E "error: |✘ Test|recorded an issue" "$LOG" | grep -v -E "CloudKit|CoreData" | sed -E 's#^/[^ ]*/(Kount[^/]*/)#\1#' | head -n 15)"
    [ -z "$detail" ] && detail="$(tail -n 15 "$LOG")"
    record "Build and unit tests" false "$detail"
  fi
fi

for check in "${checks[@]}"; do
  python3 -I -c 'import json,sys; c=json.loads(sys.argv[1]); print(("PASS  " if c["passed"] else "FAIL  ")+c["name"]+((": "+c["detail"]) if c["detail"] else ""))' "$check"
done
if [ -n "$JSON_OUT" ]; then
  printf '[%s]\n' "$(IFS=,; echo "${checks[*]}")" > "$JSON_OUT"
fi
rm -f "$LOG"
exit "$failed"
