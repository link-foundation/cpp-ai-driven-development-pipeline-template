"""Transient errors at the GitHub CLI and release artifact boundaries."""

import http.client
import io
import re
import subprocess
import urllib.error

import pytest

import check_release_needed
import github_retry


@pytest.fixture
def delays(monkeypatch):
    observed = []
    monkeypatch.setattr(github_retry.time, "sleep", observed.append)
    return observed


@pytest.mark.parametrize("command", [
    ("api", "--paginate", "--slurp", "repos/o/r/actions/runs"),
    ("api", "--method", "GET", "--paginate", "--slurp", "repos/o/r/actions/runs"),
    ("run", "view", "42"),
    ("run", "list"),
    ("release", "view", "v1.0.0"),
])
@pytest.mark.parametrize("message", [
    "Bad Gateway (HTTP 502)", "HTTP 429: Too Many Requests", "connection reset by peer",
    "context deadline exceeded", "unexpected end of JSON input",
])
def test_gh_reads_retry_transient_failures(monkeypatch, delays, command, message):
    results = iter([(1, "partial data", message), (0, "complete data", "")])
    monkeypatch.setattr(github_retry.subprocess, "run",
                        lambda args, **kwargs: subprocess.CompletedProcess(args, *next(results)))
    assert github_retry.gh(*command) == "complete data"
    assert delays == [1]


@pytest.mark.parametrize("command,message,expected_delays", [
    (("run", "rerun", "42"), "HTTP 503: Service Unavailable", [1, 2, 4]),
    (("run", "rerun", "42"), "HTTP 429: Too Many Requests", []),
    (("run", "rerun", "42"), "unexpected end of JSON input", []),
    (("run", "rerun", "42"), "request timed out", []),
    (("api", "--method", "POST", "repos/o/r/statuses/sha"), "HTTP 502", []),
    (("api", "repos/o/r/statuses/sha", "-F", "state=success"), "HTTP 502", []),
    (("api", "graphql"), "HTTP 502", []),
    (("run", "view", "42"), "permission denied (HTTP 403)", []),
    (("run", "list"), "HTTP 503: Service Unavailable", [1, 2, 4]),
])
def test_gh_attempts_are_bounded_and_writes_have_a_narrower_policy(
    monkeypatch, delays, command, message, expected_delays
):
    calls = []

    def fail(args, **kwargs):
        calls.append(args)
        return subprocess.CompletedProcess(args, 1, "", message)

    monkeypatch.setattr(github_retry.subprocess, "run", fail)
    with pytest.raises(github_retry.GhError, match=re.escape(message)):
        github_retry.gh(*command)
    assert delays == expected_delays
    assert calls == [["gh", *command]] * (len(expected_delays) + 1)


@pytest.mark.parametrize("error", [
    urllib.error.HTTPError("https://example.test", 502, "Bad Gateway", {}, None),
    urllib.error.HTTPError("https://example.test", 429, "Too Many Requests", {}, None),
    urllib.error.URLError(ConnectionResetError("connection reset by peer")),
    TimeoutError("timed out"),
    http.client.IncompleteRead(b"partial body"),
])
def test_release_get_recovers_from_transient_failures(monkeypatch, delays, error):
    calls = []

    def urlopen(request, *, timeout):
        calls.append(request)
        if len(calls) == 1:
            raise error
        return io.BytesIO(b"complete body")

    monkeypatch.setattr(check_release_needed.urllib.request, "urlopen", urlopen)
    assert check_release_needed.http_get("https://example.test", {}) == b"complete body"
    assert calls[0] is calls[1]
    assert delays == [1]


@pytest.mark.parametrize("status", [401, 403, 404, 503])
def test_release_get_preserves_missing_and_unavailable_results(monkeypatch, delays, status):
    url = "https://example.test"

    def urlopen(request, *, timeout):
        raise urllib.error.HTTPError(url, status, "test error", {}, None)

    monkeypatch.setattr(check_release_needed.urllib.request, "urlopen", urlopen)
    if status == 404:
        assert check_release_needed.http_get(url, {}) is None
    else:
        with pytest.raises(urllib.error.HTTPError) as error:
            check_release_needed.http_get(url, {})
        assert error.value.code == status
    assert delays == ([1, 2, 4] if status == 503 else [])


def test_changed_attempt_stops_mutation_retry(monkeypatch, delays):
    calls = []

    def fail(args, **kwargs):
        calls.append(args)
        return subprocess.CompletedProcess(args, 1, "", "HTTP 503")

    monkeypatch.setattr(github_retry.subprocess, "run", fail)
    with pytest.raises(RuntimeError, match="state changed"):
        github_retry.gh("run", "rerun", "42", retry_if=lambda: False)
    assert delays == [1]
    assert len(calls) == 1


def test_invalid_json_stops_after_bounded_get_retries(delays):
    def truncated(*args):
        assert args == ("api", "--method", "GET", "repos/o/r/actions/runs/42")
        return '{"id":'

    with pytest.raises(ValueError, match="Expecting value"):
        github_retry.get_json("repos/o/r/actions/runs/42", paginate=False, run_gh=truncated)
    assert delays == [1, 2, 4]
