#!/usr/bin/env bash
#
# Decide whether actions/dependency-review-action can run on this repository.

set -euo pipefail

for name in GITHUB_TOKEN GITHUB_REPOSITORY BASE_SHA HEAD_SHA; do
  if [[ -z "${!name:-}" ]]; then
    echo "$name must be set" >&2
    exit 2
  fi
done

GITHUB_API="${GITHUB_API_URL:-https://api.github.com}"
CURL_TIMEOUT="${DEPENDENCY_REVIEW_CURL_TIMEOUT:-15}"
OUTPUT="${GITHUB_OUTPUT:-/dev/stdout}"
URL="$GITHUB_API/repos/$GITHUB_REPOSITORY/dependency-graph/compare/$BASE_SHA...$HEAD_SHA"

body=$(mktemp)
trap 'rm -f "$body"' EXIT
for attempt in 1 2 3; do
  : >"$body"
  reason=network
  if status=$(curl --silent --output "$body" --write-out '%{http_code}' \
      --max-time "$CURL_TIMEOUT" --header "Authorization: Bearer $GITHUB_TOKEN" \
      --header 'Accept: application/vnd.github+json' \
      --header 'X-GitHub-Api-Version: 2022-11-28' "$URL"); then
    reason="HTTP $status"
    if [[ $status == 200 ]] && jq -se 'length == 1 and (.[0] | type == "array")' "$body" >/dev/null 2>&1; then
      echo "supported=true" >> "$OUTPUT"
      exit 0
    fi
    if [[ $status == 403 ]] && jq -se 'length == 1 and (.[0].message | test("^(the )?dependency graph (is disabled|has been disabled|is not enabled)( (for|on) (this|the) repository)?[.!]?$"; "i"))' "$body" >/dev/null 2>&1; then
      help="Ask a repository administrator to enable Settings -> Advanced Security -> Dependency graph."
      if [[ ${GITHUB_EVENT_NAME:-} == pull_request && ${1:-} != --require ]]; then
        echo "::warning title=Dependency review skipped::$help"
        echo "supported=false" >> "$OUTPUT"
        exit 0
      fi
      echo "::error::$help"
      exit 1
    fi
    case "$status" in
      429|5??) reason="transient HTTP $status" ;;
    esac
  fi
  echo "Dependency graph probe inconclusive ($reason, attempt $attempt/3)"
  if [[ ${DEPENDENCY_REVIEW_VERBOSE:-false} == true ]]; then
    jq -Rs . "$body"
  fi
  if (( attempt < 3 )); then sleep "$((attempt * 2))"; fi
done
echo "::error::Dependency graph comparison failed. Check token permissions, rate limits and connectivity."
exit 1
