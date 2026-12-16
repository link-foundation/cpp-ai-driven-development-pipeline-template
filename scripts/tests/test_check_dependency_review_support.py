"""Exercise the dependency comparison against a local API."""

from __future__ import annotations

import os
import subprocess
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT_PATH = ROOT / "scripts" / "check-dependency-review-support.sh"
WORKFLOW_PATH = ROOT / ".github" / "workflows" / "security.yml"
REPOSITORY = "owner/repo"
COMPARE_PATH = f"/repos/{REPOSITORY}/dependency-graph/compare/base-sha...head-sha"


class FakeGitHub:
    """A fake GitHub API answering the comparison with a chosen status."""

    def __init__(self, status: int) -> None:
        self.status = status
        self.body = b"[]"
        self.requests: list[tuple[str, dict[str, str]]] = []
        fake = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args) -> None:
                pass

            def do_GET(self) -> None:  # noqa: N802
                fake.requests.append((self.path, dict(self.headers)))
                if fake.status == 0:
                    self.connection.close()
                    return
                self.send_response(fake.status)
                if fake.status == 503:
                    fake.status = 200
                self.send_header("Content-Length", str(len(fake.body)))
                self.end_headers()
                self.wfile.write(fake.body)

        self._server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)
        self._thread.start()

    @property
    def url(self) -> str:
        host, port = self._server.server_address
        return f"http://{host}:{port}"

    def stop(self) -> None:
        self._server.shutdown()
        self._server.server_close()


def run_probe(api_url: str, tmp_path: Path, **overrides: str) -> tuple[subprocess.CompletedProcess, str]:
    """Run the probe and return the process and what it wrote to GITHUB_OUTPUT."""
    output = tmp_path / "github_output"
    sleep = tmp_path / "sleep"
    sleep.write_text("#!/bin/sh\nexit 0\n")
    sleep.chmod(0o755)
    env = {
        **os.environ,
        "PATH": f"{tmp_path}:{os.environ['PATH']}",
        "GITHUB_EVENT_NAME": "pull_request",
        "GITHUB_API_URL": api_url,
        "GITHUB_TOKEN": "token",
        "GITHUB_REPOSITORY": REPOSITORY,
        "BASE_SHA": "base-sha",
        "HEAD_SHA": "head-sha",
        "GITHUB_OUTPUT": str(output),
        "DEPENDENCY_REVIEW_CURL_TIMEOUT": "5",
        **overrides,
    }
    completed = subprocess.run(
        ["bash", str(SCRIPT_PATH)], env=env, capture_output=True, text=True, check=False
    )
    return completed, output.read_text(encoding="utf-8") if output.exists() else ""


@pytest.mark.parametrize("status", [0, 200, 403, 404, 429, 500, 503])
def test_comparison(tmp_path, status):
    fake = FakeGitHub(status)
    if status == 403:
        fake.body = b'{"message":"Resource not accessible by integration"}'
    try:
        completed, output = run_probe(fake.url, tmp_path)
    finally:
        fake.stop()
    success = status in (200, 503)
    assert (completed.returncode == 0) == success
    assert output == ("supported=true\n" if success else "")
    assert "Resource not accessible" not in completed.stdout
    attempts = {200: 1, 503: 2}.get(status, 3)
    assert [path for path, _ in fake.requests] == [COMPARE_PATH] * attempts
    assert fake.requests[0][1]["Authorization"] == "Bearer token"


@pytest.mark.parametrize("event", ["pull_request", "schedule", "push"])
def test_disabled_graph(tmp_path, event):
    fake = FakeGitHub(403)
    fake.body = b'{"message":"Dependency graph is disabled for this repository."}'
    try:
        completed, output = run_probe(fake.url, tmp_path, GITHUB_EVENT_NAME=event)
    finally:
        fake.stop()
    assert (completed.returncode == 0) == (event == "pull_request")
    assert output == ("supported=false\n" if event == "pull_request" else "")
    assert "Settings" in completed.stdout


@pytest.mark.parametrize("missing", ["GITHUB_TOKEN", "GITHUB_REPOSITORY", "BASE_SHA", "HEAD_SHA"])
def test_missing_inputs_are_a_usage_error(tmp_path: Path, missing: str) -> None:
    """Without an input the probe cannot ask the right question."""
    completed, output = run_probe("http://127.0.0.1:9", tmp_path, **{missing: ""})

    assert completed.returncode == 2
    assert missing in completed.stderr
    assert output == ""


def test_the_review_step_is_gated_on_the_probe() -> None:
    """The workflow runs the probe and skips the action when it says so."""
    workflow = WORKFLOW_PATH.read_text(encoding="utf-8")

    assert "run: bash scripts/check-dependency-review-support.sh" in workflow
    assert "if: steps.graph.outputs.supported == 'true'" in workflow
