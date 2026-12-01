#!/bin/bash
# Build the app and run the unit tests, and say briefly what failed.
#
#   scripts/pipeline/verify.sh [--json out.json]
#
# Used three ways: by a person, by the agent while it works, and by the pipeline after the agent
# finishes. Output is short on purpose: the agent reads it, and a long log would crowd out the task.
# Exit status: 0 when everything passed, 1 otherwise.
set -uo pipefail

JSON_OUT=""
if [ "${1:-}" = "--json" ]; then JSON_OUT="${2:?--json needs a path}"; fi

cd "$(git rev-parse --show-toplevel)"
LOG="$(mktemp -t kountr-verify.XXXXXX)"
DESTINATION="${KOUNTR_DESTINATION:-platform=iOS Simulator,name=iPhone 17}"
checks=()
failed=0

record() { # <name> <passed: true|false> <detail>
  checks+=("{\"name\": \"$1\", \"passed\": $2, \"detail\": $(python3 -c 'import json,sys; print(json.dumps(sys.argv[1]))' "$3")}")
  if [ "$2" = "false" ]; then failed=1; fi
}

# 1. The committed project must match project.yml (new files are picked up by regenerating).
if command -v xcodegen > /dev/null; then
  xcodegen generate > "$LOG" 2>&1 && record "Project generated" true "" || record "Project generated" false "$(tail -n 3 "$LOG" | tr '\n' ' ')"
fi

# 2. The What's New file must be valid JSON before the build embeds it.
if python3 -c 'import json,sys; json.load(open("Kount/Resources/WhatsNew.json"))' 2> "$LOG"; then
  record "What's New file" true ""
else
  record "What's New file" false "$(tail -n 1 "$LOG")"
fi

# 3. Build and unit tests.
if [ "$failed" -eq 0 ]; then
  # On a runner with no signing identity the two StoreKit purchase tests cannot pass; CI sets this.
  if [ -n "${KOUNTR_SKIP_STOREKIT_PURCHASES:-}" ]; then export TEST_RUNNER_KOUNTR_SKIP_STOREKIT_PURCHASES=1; fi
  xcodebuild test -project Kount.xcodeproj -scheme Kount -destination "$DESTINATION" \
    -only-testing:KountTests > "$LOG" 2>&1
  status=$?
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
  python3 -c 'import json,sys; c=json.loads(sys.argv[1]); print(("PASS  " if c["passed"] else "FAIL  ")+c["name"]+((": "+c["detail"]) if c["detail"] else ""))' "$check"
done
if [ -n "$JSON_OUT" ]; then
  printf '[%s]\n' "$(IFS=,; echo "${checks[*]}")" > "$JSON_OUT"
fi
rm -f "$LOG"
exit "$failed"
