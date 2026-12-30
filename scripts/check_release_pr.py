"""Verify registration of pull_request workflows for the manual release PR."""

import json
import os
import re
import sys
import time

from github_retry import gh

# These workflows have no PR path filters. Also check any optional runs observed.
REQUIRED = {f".github/workflows/{name}.yml" for name in ("release", "security", "docs")}
DELAYS = (5, 10, 15, 30)


def check(repository, number, sha):
    if not re.fullmatch(r"[1-9][0-9]*", number) or not re.fullmatch(r"[0-9a-f]{40}", sha):
        raise ValueError("Missing or invalid release PR number or head SHA")
    label = f"PR #{number} at {sha}"
    endpoint = f"repos/{repository}/actions/runs?event=pull_request&head_sha={sha}&per_page=100"
    for delay in (0, *DELAYS):
        if delay:
            time.sleep(delay)
        pages = json.loads(gh("api", "--method", "GET", "--paginate", "--slurp", endpoint))
        runs = [run for page in pages for run in page["workflow_runs"]
                if run["event"] == "pull_request" and run["head_sha"] == sha
                and any(pr["number"] == int(number) for pr in run["pull_requests"])]
        if os.getenv("CI_VERBOSE", "").lower() == "true":
            print(f"{label}: {len(runs)} matching runs")
        if any(run["conclusion"] == "action_required" for run in runs):
            raise ValueError(f"{label} requires approval. Review the changes and select "
                             "Approve workflows to run before relying on checks.")
        if any(run["conclusion"] not in (None, "success", "skipped", "neutral") for run in runs):
            raise ValueError(f"{label} has unsuccessful validation. Inspect the PR checks.")
        missing = REQUIRED - {run["path"] for run in runs}
        if not missing:
            print(f"{label}: workflows registered. Wait for passing checks before merging.")
            return
    raise ValueError(f"{label} missing validation: {', '.join(sorted(missing))}. "
                     "Review the PR and check for pending workflow approval.")


def main():
    try:
        check(os.environ["GITHUB_REPOSITORY"], os.environ["PR_NUMBER"], os.environ["PR_HEAD_SHA"])
    except (KeyError, TypeError, ValueError, RuntimeError, OSError) as error:
        message = str(error).replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")
        print(f"::error title=Release PR validation::{message}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
