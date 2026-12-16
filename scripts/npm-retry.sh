#!/usr/bin/env bash
# Keep npm's exit status and diagnostics, including on the last attempt.
set -eu
log=$(mktemp)
trap 'rm -f "$log"' EXIT
for attempt in 1 2 3; do
  if npm "$@" >"$log" 2>&1; then
    cat "$log"
    exit 0
  else
    status=$?
  fi
  cat "$log" >&2
  if (( attempt == 3 )) || ! grep -Eq '^npm (error|ERR!) code (ENETUNREACH|ECONNRESET|EAI_AGAIN|ETIMEDOUT|ECONNREFUSED|E429|E5[0-9]{2})$' "$log"; then
    exit "$status"
  fi
  echo "Retrying npm after transient failure (attempt $attempt/3)"
  sleep "$((5 * attempt))"
done
