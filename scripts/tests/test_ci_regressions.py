"""CI regressions using temporary repositories and a local npm stub."""

import os
from pathlib import Path
import subprocess

import pytest

import detect_code_changes as changes
import version_and_commit as release

ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.parametrize("event", ["push", "pull_request", "fallback"])
def test_rename_to_docs(make_repo, monkeypatch, event, capsys):
    repo = make_repo()
    repo.git("config", "diff.renames", "true")
    source = repo.write("source.cpp", "code")
    base = repo.commit()
    dest = "docs/é\n::error::moved.md"
    (repo.path / "docs").mkdir()
    source.rename(repo.path / dest)
    head = repo.commit()
    monkeypatch.setenv("GITHUB_EVENT_NAME", event)
    monkeypatch.setenv("GITHUB_BASE_SHA", base)
    monkeypatch.setenv("GITHUB_HEAD_SHA", head)
    if event == "push":
        monkeypatch.setenv("GITHUB_EVENT_BEFORE", base)
    files = changes.get_changed_files()
    assert set(files) == {"source.cpp", dest}
    assert all(changes.classify(files).values())
    assert changes.main() == 0
    assert "\n::error::moved" not in capsys.readouterr().out


@pytest.mark.parametrize("code,count,status", [
    ("ENETUNREACH", 2, 0), ("EAI_AGAIN", 2, 0), ("ECONNRESET", 3, 42), ("EUSAGE", 1, 42),
])
def test_npm_retry(tmp_path, code, count, status):
    npm = tmp_path / "npm"
    npm.write_text("""#!/bin/sh
echo "$*" >> calls
if [ "$CODE" != ECONNRESET ] && [ "$(wc -l < calls)" -gt 1 ]; then exit 0; fi
echo "npm error code $CODE" >&2
exit 42
""")
    sleep = tmp_path / "sleep"
    sleep.write_text("#!/bin/sh\nexit 0\n")
    for stub in (sleep, npm):
        stub.chmod(0o755)
    result = subprocess.run(
        ["bash", ROOT / "scripts/npm-retry.sh", "ci", "--ignore-scripts"], cwd=tmp_path,
        env={**os.environ, "PATH": f"{tmp_path}:{os.environ['PATH']}", "CODE": code},
        capture_output=True, text=True,
    )
    assert result.returncode == status
    assert code in result.stderr
    assert (tmp_path / "calls").read_text().splitlines() == ["ci --ignore-scripts"] * count


def test_stale_manifest_blocks_push(make_repo, monkeypatch):
    repo = make_repo()
    monkeypatch.setattr(release.cp, "write_vcpkg_version", lambda *args: False)
    with pytest.raises(release.ReleaseError, match="vcpkg"):
        release.release(repo.layout, "patch")
    assert repo.git("rev-parse", "origin/main") == repo.git("rev-parse", "HEAD^")


def test_wrong_tag_blocks_tag_push(make_repo, monkeypatch):
    repo = make_repo()
    original = release.cp.git

    def git(*args, **kwargs):
        if "tag" in args and "-a" in args:
            args = (*args, "HEAD^")
        return original(*args, **kwargs)

    monkeypatch.setattr(release.cp, "git", git)
    with pytest.raises(release.ReleaseError, match="tag"):
        release.release(repo.layout, "patch")
    assert not repo.git("ls-remote", "--tags", "origin")


def test_actions_updates_are_independent():
    import yaml

    config = yaml.safe_load((ROOT / ".github/dependabot.yml").read_text())
    actions = next(u for u in config["updates"] if u["package-ecosystem"] == "github-actions")
    # Only steps from the same CodeQL release must move together.
    assert actions["groups"] == {"codeql": {"patterns": ["github/codeql-action/*"]}}
