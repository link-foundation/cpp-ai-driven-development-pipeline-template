"""Exercise the manual request job without dispatching a release."""

import json
from pathlib import Path

import pytest

import check_release_pr as checks

SHA = "a" * 40
RUNS = [dict(path=path, event="pull_request", head_sha=SHA,
             pull_requests=[{"number": 85}], conclusion=None) for path in sorted(checks.REQUIRED)]


@pytest.fixture
def api(monkeypatch):
    monkeypatch.setenv("GITHUB_REPOSITORY", "owner/repo")
    monkeypatch.setenv("PR_NUMBER", "85")
    monkeypatch.setenv("PR_HEAD_SHA", SHA)
    sleeps = []
    monkeypatch.setattr(checks.time, "sleep", sleeps.append)

    def serve(*responses):
        replies = iter(responses)

        def read(*args):
            assert args == ("api", "--method", "GET", "--paginate", "--slurp",
                            f"repos/owner/repo/actions/runs?event=pull_request&head_sha={SHA}&per_page=100")
            return json.dumps([{"workflow_runs": runs} for runs in next(replies, responses[-1])])

        monkeypatch.setattr(checks, "gh", read)
        return sleeps

    return serve


def test_delayed_registration_on_multiple_pages(api, capsys):
    sleeps = api([[]], [RUNS[:1]], [RUNS[:1], RUNS[1:]])
    assert checks.main() == 0
    assert sleeps == list(checks.DELAYS[:2])
    assert "Wait for passing checks" in capsys.readouterr().out


@pytest.mark.parametrize("conclusion,message", [
    ("action_required", "Approve workflows to run"), ("failure", "unsuccessful"),
])
def test_blocked_run_overrides_other_checks(api, capsys, conclusion, message):
    sleeps = api([RUNS, [dict(RUNS[0], path="optional", conclusion=conclusion)]])
    assert checks.main() == 1
    assert not sleeps
    assert message in capsys.readouterr().out


@pytest.mark.parametrize("unrelated", [
    [], [dict(RUNS[0], head_sha="b" * 40)], [dict(RUNS[0], event="push")],
    [dict(RUNS[0], pull_requests=[{"number": 86}])],
])
def test_absent_validation_is_bounded(api, capsys, unrelated):
    sleeps = api([RUNS[1:] + unrelated])
    assert checks.main() == 1
    assert sleeps == list(checks.DELAYS)
    assert "missing validation" in capsys.readouterr().out


def test_missing_action_output_fails_before_read(api, monkeypatch):
    monkeypatch.setenv("PR_HEAD_SHA", "")
    monkeypatch.setattr(checks, "gh", lambda *args: pytest.fail("unexpected read"))
    assert checks.main() == 1


def test_request_workflow_uses_scoped_token_and_exact_outputs():
    workflow = (Path(__file__).resolve().parents[2] / ".github/workflows/release.yml").read_text()
    job = workflow.split("\n  changelog-pr:\n")[1].split("\n  pipeline-status:")[0]
    for expected in ("actions: read", "Approve workflows to run", "actions/create-github-app-token@",
                     "repositories: ${{ github.event.repository.name }}", "permission-contents: write",
                     "permission-pull-requests: write", "steps.app.outputs.token || secrets.GITHUB_TOKEN",
                     "steps.request.outputs.pull-request-number", "steps.request.outputs.pull-request-head-sha",
                     "python3 scripts/check_release_pr.py"):
        assert expected in job
    assert "approve_pending_deployments" not in job
