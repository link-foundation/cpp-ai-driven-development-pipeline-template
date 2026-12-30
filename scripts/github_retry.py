"""Bounded retries for GitHub CLI operations and read-only HTTP probes."""

from __future__ import annotations

import http.client
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
from typing import Callable, TypeVar

T = TypeVar("T")
DELAYS = (1, 2, 4)
HTTP_STATUS = re.compile(r"\bHTTP\s+(\d{3})\b", re.IGNORECASE)
CONNECTION_ERROR = re.compile(
    r"connection (?:reset|refused|aborted|closed)|broken pipe|network is unreachable|"
    r"temporary failure in name resolution|tls handshake timeout",
    re.IGNORECASE,
)
READ_ERROR = re.compile(
    r"timeout|timed out|deadline exceeded|unexpected end of JSON input|unexpected EOF|^EOF$",
    re.IGNORECASE,
)


def retry(operation: Callable[[], T], transient: Callable[[Exception], bool], label: str) -> T:
    for delay in DELAYS:
        try:
            return operation()
        except Exception as error:
            if not transient(error):
                raise
            if os.environ.get("CI_VERBOSE", "").lower() == "true":
                print(f"{label}: transient failure, retrying in {delay}s", file=sys.stderr)
            time.sleep(delay)
    return operation()


def transient_status(status: int, *, read_only: bool) -> bool:
    return 500 <= status <= 599 or (read_only and status == 429)


def transient_http_get(error: Exception) -> bool:
    if isinstance(error, urllib.error.HTTPError):
        return transient_status(error.code, read_only=True)
    if isinstance(error, urllib.error.URLError):
        error = error.reason
    return (
        isinstance(error, (ConnectionError, TimeoutError, http.client.IncompleteRead))
        or bool(CONNECTION_ERROR.search(str(error)))
        or bool(READ_ERROR.search(str(error)))
    )


class GhError(RuntimeError):
    def __init__(self, label: str, stderr: str):
        self.stderr = stderr
        super().__init__(f"{label}: {stderr}")


def api_is_get(args: tuple[str, ...]) -> bool:
    if "graphql" in args:
        return False
    method = None
    for index, arg in enumerate(args):
        option, equals, value = arg.partition("=")
        if option in {"--method", "-X"}:
            method = value if equals else (args[index + 1] if index + 1 < len(args) else "")
        elif arg.startswith("-X"):
            method = arg[2:]
    if method is not None:
        return method.upper() == "GET"
    # gh defaults to POST when supplying fields or a request body.
    return not any(
        arg.startswith(("-f", "-F"))
        or arg.partition("=")[0] in {"--field", "--raw-field", "--input"}
        for arg in args
    )


def gh(*args: str, retry_if: Callable[[], bool] | None = None) -> str:
    command = args[:2]
    read_only = (
        (args[:1] == ("api",) and api_is_get(args[1:]))
        or command in {("run", "view"), ("run", "list"), ("release", "view")}
    )
    rerun = command == ("run", "rerun")
    label = "gh api" if args[:1] == ("api",) else " ".join(("gh", *command))

    first = True

    def invoke() -> str:
        nonlocal first
        if not first and retry_if is not None and not retry_if():
            raise RuntimeError(f"{label}: state changed before retry")
        first = False
        result = subprocess.run(["gh", *args], capture_output=True, text=True, check=False)
        if result.returncode:
            raise GhError(label, result.stderr.strip())
        return result.stdout

    def transient(error: Exception) -> bool:
        if not isinstance(error, GhError) or not (read_only or rerun):
            return False
        status = HTTP_STATUS.search(error.stderr)
        if status:
            return transient_status(int(status[1]), read_only=read_only)
        return bool(
            CONNECTION_ERROR.search(error.stderr)
            or (read_only and READ_ERROR.search(error.stderr))
        )

    return retry(invoke, transient, label)


def get_json(endpoint: str, *, paginate: bool = True, run_gh: Callable[..., str] = gh):
    """Retry undecodable GET responses even when gh exits successfully."""
    flags = ("--paginate", "--slurp") if paginate else ()

    def read():
        return json.loads(run_gh("api", "--method", "GET", *flags, endpoint))

    return retry(read, lambda error: isinstance(error, json.JSONDecodeError),
                 f"GET {endpoint.split('?')[0]} returned invalid JSON")
