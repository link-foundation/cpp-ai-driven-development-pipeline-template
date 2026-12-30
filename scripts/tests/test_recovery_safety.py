"""Mutation boundary for completed attempts, including mixed and truncated pages."""

import json

import pytest

import unacquired_jobs as uj

CAPACITY = dict(id=1, name="macOS", status="completed", conclusion="cancelled",
                steps=[], runner_name="")
TEST = dict(id=2, name="tests", status="completed", conclusion="failure", runner_name="hosted",
            steps=[{"name": "Unit tests", "conclusion": "failure"}])
GATE = dict(TEST, name="Pipeline Status",
            steps=[{"name": "Check aggregate pipeline status", "conclusion": "failure"}])
RUN = dict(id=42, run_attempt=1, status="completed", conclusion="failure",
           workflow_id=7, head_branch="feature/a&b", event="pull_request")
MARKER = "The job was not acquired by Runner of type hosted even after multiple attempts"


def mutations(jobs, *, total=None, run=RUN, latest=RUN, diagnostic=""):
    writes = []

    def api(*args):
        path = args[-1]
        if args[:2] == ("run", "rerun"):
            writes.append(args)
            return ""
        if "/jobs?" in path:
            return json.dumps([{"total_count": len(jobs) if total is None else total, "jobs": [job]}
                               for job in jobs])
        if "/annotations?" in path:
            message = MARKER if "/1/" in path else diagnostic
            return json.dumps([[{"message": message}]])
        if "/workflows/" in path:
            assert "/workflows/7/runs?" in path
            assert "branch=feature%2Fa%26b" in path and "event=pull_request" in path
            return json.dumps({"workflow_runs": [latest]})
        assert path.endswith("/actions/runs/42")
        return json.dumps(run)

    options = uj.parse_args(["rerun", "--repository", "o/r", "--run-id", "42", "--attempt", "1"])
    uj.rerun(options, api)
    return writes


@pytest.mark.parametrize("other", [TEST, dict(TEST, conclusion="timed_out"),
                                   dict(CAPACITY, id=2), GATE, dict(TEST, name="Pipeline Status")])
def test_unrelated_failure_or_cancellation_blocks_replay(other):
    assert not mutations([CAPACITY, other], diagnostic="Process completed with exit code 1.")


@pytest.mark.parametrize("jobs,total", [([CAPACITY], 2), ([CAPACITY, CAPACITY], 2),
                                        ([CAPACITY], True), ([dict(CAPACITY, id=None)], 1)])
def test_incomplete_attempt_is_rejected(jobs, total):
    with pytest.raises(ValueError):
        mutations(jobs, total=total)


@pytest.mark.parametrize("change", [dict(run_attempt=2), dict(status="queued"),
                                    dict(conclusion="success"), dict(id=43)])
def test_live_attempt_and_latest_must_still_match(change):
    assert not mutations([CAPACITY], run=dict(RUN, **change))
    assert not mutations([CAPACITY], latest=dict(RUN, **change))


def test_only_proven_gate_propagation_is_allowed():
    diagnostic = "macOS. GitHub could not provide a runner, so no code ran in this job"
    assert mutations([CAPACITY, GATE], diagnostic=diagnostic)
    assert not mutations([CAPACITY, GATE], diagnostic="other. " + diagnostic)
    assert not mutations([CAPACITY, dict(TEST, name="Pipeline Status")], diagnostic=diagnostic)
    assert mutations([CAPACITY, dict(TEST, conclusion="skipped")])
