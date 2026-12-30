#!/usr/bin/env python3
"""Find, report and re-run the jobs of a run that GitHub never started.

When hosted capacity runs out (macOS arm64 is the usual case), GitHub gives up
on a queued job with the annotation "The job was not acquired by Runner of
type hosted even after multiple attempts". The job ends `cancelled` (sometimes
`failure`) with no steps and no runner. No code ran, yet the build gate, the
release and the Pipeline Status gate treat it like a test failure, and nothing
retried it (issue #19).

A job counts as *unacquired* only when all of these hold:

* its conclusion is `cancelled` or `failure`;
* it has no steps and no runner (`runner_name` is empty);
* one of its check-run annotations says it "was not acquired by Runner".

The annotation is what separates an infrastructure failure from a queued job
that a newer push or a person cancelled: both of those also end without a
runner and without steps, and neither should be re-run. A job that ran steps
and failed is never unacquired.

Subcommands:

``report``
    Used by scripts/check-pipeline-status.sh while the run is in progress.
    Prints one ``::error`` annotation naming the unacquired jobs of the current
    attempt (``GITHUB_REPOSITORY``, ``GITHUB_RUN_ID``, ``GITHUB_RUN_ATTEMPT``),
    so the gate states the cause. It never changes the exit status of the
    gate: nothing was tested, so the gate stays red. API errors only warn.

``rerun``
    Used by .github/workflows/rerun-infrastructure-failures.yml after a run
    completed. Runs ``gh run rerun --failed`` when the given attempt has an
    unacquired job, no independent failures and fewer than ``--max-attempts`` attempts were made;
    ``--failed`` also re-runs the jobs that depend on it, so the build,
    release and status gates are evaluated again. When the attempts are used
    up it exits 1 with the command a maintainer can run later.

Set ``CI_VERBOSE=true`` to print every candidate job and its annotations.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from typing import Callable, Dict, Iterable, List, Mapping
from urllib.parse import urlencode

from github_retry import gh

NOT_ACQUIRED = "was not acquired by Runner"
FAILED_CONCLUSIONS = {"cancelled", "failure"}
MAX_ATTEMPTS = 3

Gh = Callable[..., str]


def verbose() -> bool:
    return os.environ.get("CI_VERBOSE", "").lower() == "true"


def never_started(job: Mapping) -> bool:
    """A failed or cancelled job that has neither steps nor a runner."""
    return (
        job.get("conclusion") in FAILED_CONCLUSIONS
        and job.get("steps") == []
        and "runner_name" in job and job["runner_name"] in ("", None)
    )


def unacquired(jobs: Iterable[Mapping], annotations: Mapping[int, List[str]]) -> List[str]:
    """Names of the jobs GitHub could not hand to a hosted runner.

    ``annotations`` maps a job id to the messages of its check-run annotations.
    """
    return [
        job["name"]
        for job in jobs
        if never_started(job)
        and any(NOT_ACQUIRED in message for message in annotations.get(job["id"], []))
    ]


def decide(names: List[str], attempt: int, max_attempts: int = MAX_ATTEMPTS) -> str:
    """Return ``rerun``, ``give-up`` or ``nothing`` for a completed attempt."""
    if not names:
        return "nothing"
    return "rerun" if attempt < max_attempts else "give-up"


def capacity_diagnostic(names: List[str]) -> str:
    scope = "this job" if len(names) == 1 else "these jobs"
    return f"{', '.join(names)}. GitHub could not provide a runner, so no code ran in {scope}"


def aggregate_failure(job: Mapping) -> bool:
    steps = job.get("steps")
    return (
        job.get("name") == "Pipeline Status" and job.get("conclusion") == "failure"
        and isinstance(steps, list)
        and all(isinstance(step, dict) and step.get("conclusion") in ("success", "skipped", "failure")
                for step in steps)
        and [step.get("name") for step in steps if step["conclusion"] == "failure"]
        == ["Check aggregate pipeline status"]
    )


def find_unacquired(repository: str, run_id: str, attempt: str, run_gh: Gh = gh,
                    *, for_replay: bool = False) -> List[str]:
    """Read the attempt's jobs and the annotations of the jobs that never started."""
    pages = json.loads(
        run_gh(
            "api",
            "--method",
            "GET",
            "--paginate",
            "--slurp",
            f"repos/{repository}/actions/runs/{run_id}/attempts/{attempt}/jobs?per_page=100",
        )
    )
    if not isinstance(pages, list) or not pages or any(
        not isinstance(page, dict) or not isinstance(page.get("jobs"), list)
        or type(page.get("total_count")) is not int for page in pages
    ):
        raise ValueError("Expected job pages with total_count")
    jobs = [job for page in pages for job in page["jobs"]]
    if (any(page["total_count"] != len(jobs) for page in pages)
            or any(not isinstance(job, dict) or type(job.get("id")) is not int or job["id"] <= 0
                   for job in jobs)
            or len({job["id"] for job in jobs}) != len(jobs)):
        raise ValueError("Incomplete or duplicate attempt jobs")
    annotations: Dict[int, List[str]] = {}
    for job in jobs:
        if not never_started(job) and not (for_replay and aggregate_failure(job)):
            continue
        endpoint = f"repos/{repository}/check-runs/{job['id']}/annotations?per_page=100"
        annotation_pages = json.loads(run_gh("api", "--method", "GET", "--paginate", "--slurp", endpoint))
        if not isinstance(annotation_pages, list) or not annotation_pages or any(
            not isinstance(page, list) for page in annotation_pages
        ):
            raise ValueError(f"Expected annotation pages from {endpoint}")
        items = [item for page in annotation_pages for item in page]
        if any(not isinstance(item, dict) or not isinstance(item.get("message"), str) for item in items):
            raise ValueError(f"Malformed annotation from {endpoint}")
        annotations[job["id"]] = [item["message"] for item in items]
        if verbose():
            print(f"{job['name']} ({job.get('conclusion')}): {annotations[job['id']]}")
    names = unacquired(jobs, annotations)
    if for_replay and names:
        # The gate itself reports the affected prerequisites via report().
        prefix = capacity_diagnostic(names)
        for job in jobs:
            if job.get("status") != "completed":
                raise ValueError("Expected a completed attempt")
            if job.get("conclusion") in ("success", "skipped") or unacquired([job], annotations):
                continue
            if aggregate_failure(job) and any(
                message.startswith(prefix) for message in annotations[job["id"]]
            ):
                continue
            print(f"Skipping replay: unexplained failure or cancellation in job {job['id']}")
            return []
    return names


def report(options: argparse.Namespace, run_gh: Gh = gh) -> int:
    repository = os.environ.get("GITHUB_REPOSITORY", "")
    run_id = os.environ.get("GITHUB_RUN_ID", "")
    attempt = os.environ.get("GITHUB_RUN_ATTEMPT", "1")
    if not (repository and run_id and os.environ.get("GH_TOKEN")):
        if verbose():
            print("No GH_TOKEN or run context; skipping the runner-acquisition check.")
        return 0
    try:
        names = find_unacquired(repository, run_id, attempt, run_gh)
    except (RuntimeError, ValueError, KeyError) as error:
        print(f"::warning title=Runner acquisition not checked::{error}")
        return 0
    if names:
        print(
            f"::error title=Hosted runner not acquired::{capacity_diagnostic(names)}. "
            "rerun-infrastructure-failures.yml retries isolated capacity failures "
            f"automatically (up to {options.max_attempts} attempts). "
            "Inspect other failures before manually retrying."
        )
    return 0


def still_current(options: argparse.Namespace, run_gh: Gh) -> bool:
    """Only the newest run for this workflow, branch and event may be replayed."""
    base = f"repos/{options.repository}/actions"
    run = json.loads(run_gh("api", "--method", "GET", f"{base}/runs/{options.run_id}"))
    if not run.get("head_branch") or not run.get("event") or type(run.get("workflow_id")) is not int:
        return False
    query = urlencode({"branch": run["head_branch"], "event": run["event"], "per_page": 1})
    endpoint = f"{base}/workflows/{run['workflow_id']}/runs?{query}"
    latest = json.loads(run_gh("api", "--method", "GET", endpoint))["workflow_runs"]
    return isinstance(latest, list) and len(latest) == 1 and all(
        item.get("id") == options.run_id and type(item.get("run_attempt")) is int
        and item["run_attempt"] == options.attempt
        and item.get("status") == "completed" and item.get("conclusion") in FAILED_CONCLUSIONS
        for item in (run, latest[0])
    )


def rerun(options: argparse.Namespace, run_gh: Gh = gh) -> int:
    names = find_unacquired(options.repository, options.run_id, str(options.attempt), run_gh, for_replay=True)
    verdict = decide(names, options.attempt, options.max_attempts)
    listed = ", ".join(names)
    command = f"gh run rerun {options.run_id} --failed --repo {options.repository}"
    if verdict == "nothing":
        print(
            f"No runner-acquisition failures eligible for replay in attempt {options.attempt}; "
            "leaving the run as it is."
        )
        return 0
    if verdict == "give-up":
        print(
            f"::error title=Hosted runner not acquired::{listed} found no hosted runner "
            f"in {options.attempt} attempts. GitHub's runner capacity is outside this "
            f"repository: re-run it later with `{command}`."
        )
        return 1
    if not still_current(options, run_gh):
        print("Skipping replay: attempt changed or run superseded.")
        return 0
    print(
        f"::warning title=Hosted runner not acquired::{listed} (attempt {options.attempt}); "
        "re-running the failed jobs and the jobs that depend on them."
    )
    if options.dry_run:
        print(f"Dry run: would run `{command}`.")
    else:
        args = ("run", "rerun", str(options.run_id), "--failed", "--repo", options.repository)
        if run_gh is gh:
            gh(*args, retry_if=lambda: still_current(options, run_gh))
        else:
            run_gh(*args)
    return 0


def parse_args(argv: List[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--max-attempts", type=int, default=MAX_ATTEMPTS)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("report", help="annotate the unacquired jobs of the current run")
    rerun_parser = commands.add_parser("rerun", help="re-run a completed run's unacquired jobs")
    rerun_parser.add_argument("--repository", required=True)
    rerun_parser.add_argument("--run-id", required=True, type=int)
    rerun_parser.add_argument("--attempt", required=True, type=int)
    rerun_parser.add_argument("--dry-run", action="store_true")
    return parser.parse_args(argv)


def main(argv: List[str] | None = None) -> int:
    options = parse_args(sys.argv[1:] if argv is None else argv)
    return report(options) if options.command == "report" else rerun(options)


if __name__ == "__main__":
    sys.exit(main())
