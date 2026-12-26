"""Policy tests for .github/workflows: the invariants that docs/ci-cd.md
promises and that actionlint and zizmor do not check.

The workflows are parsed as text (jobs at two spaces, steps at six), like the
Python template does, so the tests need no YAML library.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import textwrap
from pathlib import Path
from typing import Dict, List

import pytest

ROOT = Path(__file__).resolve().parents[2]
WORKFLOWS = sorted(path for path in (ROOT / ".github" / "workflows").iterdir()
                   if path.suffix in {".yml", ".yaml"})
WRITE_GROUP = "group: repository-main-write"
# Jobs that push the release commit and tag keep the checkout credentials.
PUSHING_JOBS = {"auto-release", "manual-release"}


def jobs(path: Path) -> Dict[str, str]:
    text = path.read_text(encoding="utf-8")
    body = text.split("\njobs:\n", 1)[1]
    parts = re.split(r"^  ([A-Za-z0-9_-]+):\n", body, flags=re.MULTILINE)
    return dict(zip(parts[1::2], parts[2::2]))


def steps(job: str) -> List[str]:
    # Comments before the next job would otherwise end up in the last step.
    code = re.sub(r"^\s*#.*\n", "", job, flags=re.MULTILINE)
    return re.split(r"^      - ", code, flags=re.MULTILINE)[1:]


def all_steps():
    for path in WORKFLOWS:
        for name, job in jobs(path).items():
            for step in steps(job):
                yield path.name, name, step


def test_workflows_are_found() -> None:
    names = {path.name for path in WORKFLOWS}
    assert {"release.yml", "docs.yml", "security.yml", "links.yml", "workflows.yml"} <= names


def floating_runner_labels(text: str) -> list[str]:
    fields = re.findall(r"^\s*(?:- )?(?:runs-on|os):[^\n]*(?:\n[ \t]+-[^\n]*)*",
                        text, re.MULTILINE)
    return [field for field in fields
            if re.search(r"[a-z]+-latest\b", re.sub(r"#[^\n]*", "", field))]


@pytest.mark.parametrize("path", WORKFLOWS, ids=lambda p: p.name)
def test_runner_images_are_explicit(path: Path) -> None:
    assert not floating_runner_labels(path.read_text()), path.name


@pytest.mark.parametrize("field", ["runs-on: ubuntu-latest", "os: macos-latest",
                                  "os: [ubuntu-24.04, windows-latest]",
                                  "runs-on:\n      - ubuntu-latest"])
def test_floating_runner_policy_catches_scalar_and_list_labels(field: str) -> None:
    assert floating_runner_labels(field)


@pytest.mark.parametrize("path", WORKFLOWS, ids=lambda p: p.name)
def test_git_initial_branch_is_set_before_checkout(path: Path) -> None:
    global_config = path.read_text().split("\njobs:\n", 1)[0]
    assert "\nenv:\n" in global_config, path.name
    assert "GIT_CONFIG_COUNT: '1'" in global_config, path.name
    assert "GIT_CONFIG_KEY_0: init.defaultBranch" in global_config, path.name
    assert "GIT_CONFIG_VALUE_0: main" in global_config, path.name


def test_sensitive_action_namespaces_require_hash_pins() -> None:
    policy = (ROOT / ".github/zizmor.yml").read_text()
    for namespace in ("lycheeverse", "zizmorcore", "NuGet"):
        assert f"{namespace}/*: ref-pin" not in policy
    assert "'*': hash-pin" in policy


@pytest.mark.parametrize("path", WORKFLOWS, ids=lambda p: p.name)
def test_least_privilege_default(path: Path) -> None:
    assert "\npermissions:\n  contents: read\n" in path.read_text(encoding="utf-8")


@pytest.mark.parametrize("path", WORKFLOWS, ids=lambda p: p.name)
def test_every_job_has_a_timeout(path: Path) -> None:
    for name, job in jobs(path).items():
        assert re.search(r"^    timeout-minutes: \d+$", job, re.MULTILINE), f"{path.name}:{name}"


@pytest.mark.parametrize("path", WORKFLOWS, ids=lambda p: p.name)
def test_pipeline_status_needs_every_other_job(path: Path) -> None:
    workflow = jobs(path)
    status = workflow.pop("pipeline-status")
    needs = set(re.findall(r"^      - ([a-z0-9-]+)$", status.split("    steps:")[0], re.MULTILINE))
    needs |= set(re.findall(r"[\[ ,]([a-z0-9-]+)(?=[,\]])", status.split("\n    needs:")[1].split("\n")[0]))
    assert needs == set(workflow), f"{path.name}: pipeline-status misses {set(workflow) - needs}"
    assert "    if: always()" in status


def test_checkouts_drop_credentials_except_in_pushing_jobs() -> None:
    for workflow, job, step in all_steps():
        if not step.startswith("uses: actions/checkout@"):
            continue
        if job in PUSHING_JOBS:
            assert "persist-credentials: true" in step, f"{workflow}:{job}"
        else:
            assert "persist-credentials: false" in step, f"{workflow}:{job}"


def test_jobs_that_write_share_the_main_write_group() -> None:
    for path in WORKFLOWS:
        for name, job in jobs(path).items():
            # Preflight probes an invalid ref, without writing.
            writer = "contents: write" in job or "pages: write" in job
            if writer and name != "release-preflight":
                assert WRITE_GROUP in job, f"{path.name}:{name}"
                assert "cancel-in-progress: false" in job, name
                assert "queue: max" in job, name
            else:
                assert WRITE_GROUP not in job, f"{path.name}:{name}"


@pytest.mark.parametrize("path", WORKFLOWS, ids=lambda p: p.name)
def test_checks_preserve_push_commits_and_independent_runs(path: Path) -> None:
    headers = path.read_text().split("\njobs:\n", 1)[0]
    assert "\nconcurrency:" not in headers
    if "  pull_request:" in headers:
        assert "types: [opened, synchronize, reopened, ready_for_review]" in headers

    sync = "github.event_name == 'pull_request' && github.event.action == 'synchronize'"
    expected_group = (
        "check-${{ github.workflow }}-${{ "
        f"({sync} && github.ref) || (github.event_name == 'push' && github.sha) || github.run_id "
        "}}-"
    )
    matrix_suffix = {"codeql": "${{ matrix.language }}", "test": "${{ matrix.name }}"}
    for name, job in jobs(path).items():
        if WRITE_GROUP in job or name in {"pipeline-status", "rerun"}:
            continue
        job_config = job.split("    steps:", 1)[0]
        group = re.search(r"^      group: >-\n((?:^        .+\n)+)", job_config, re.MULTILINE)
        assert group, name
        suffix = f"-{matrix_suffix[name]}" if name in matrix_suffix else ""
        assert " ".join(group[1].split()) == expected_group + name + suffix
        assert f"      cancel-in-progress: ${{{{ {sync} }}}}" in job_config


def test_third_party_actions_are_pinned_by_hash() -> None:
    for path in WORKFLOWS:
        for action in re.findall(r"^ +(?:- )?uses: (\S+)", path.read_text(encoding="utf-8"),
                                 re.MULTILINE):
            if action.startswith("docker://"):
                assert re.search(r"@sha256:[0-9a-f]{64}$", action), action
            elif not action.startswith("./"):
                assert re.search(r"@[0-9a-f]{40}$", action), f"{path.name}: {action}"


def test_pin_policy_has_no_namespace_exemptions_and_dependabot_is_enabled() -> None:
    assert "ref-pin" not in (ROOT / ".github/zizmor.yml").read_text()
    assert "package-ecosystem: github-actions" in (ROOT / ".github/dependabot.yml").read_text()


def test_security_gates_findings_and_full_audits_independently_of_dependency_review() -> None:
    workflow = jobs(ROOT / ".github/workflows/security.yml")
    codeql = workflow["codeql"]
    assert "output: security-reports/codeql" in codeql
    assert "python3 scripts/check_sarif.py security-reports/codeql" in codeql
    assert "if: always()" in codeql
    for name in ("python-audit", "native-audit"):
        job = workflow[name]
        assert "    if:" not in job.split("    steps:", 1)[0]
        assert "continue-on-error" not in job
        assert "if: always()" in job
        assert f"      - {name}" in workflow["pipeline-status"]


def test_python_audit_covers_explicit_pipx_tools() -> None:
    requirements = (ROOT / "scripts/requirements-ci.txt").read_text()
    requirements += (ROOT / "scripts/requirements-security.txt").read_text()
    for path in WORKFLOWS:
        for tool in re.findall(r"pipx run ([\w-]+==[\w.]+)", path.read_text()):
            assert tool in requirements.splitlines(), f"Unaudited workflow tool: {tool}"


def test_changelog_exception_receives_pr_author_not_workflow_actor() -> None:
    job = jobs(ROOT / ".github/workflows/release.yml")["changelog"]
    check = next(step for step in steps(job) if "scripts/check_changelog_fragment.py" in step)
    assert "PR_AUTHOR: ${{ github.event.pull_request.user.login }}" in check


@pytest.mark.parametrize("pin", ["zizmor==1.32.0", "zizmor==9.8.7", ""])
def test_both_zizmor_passes_follow_the_manifest(tmp_path, pin) -> None:
    """Run the actual workflow shell commands without installing a linter."""
    manifests = tmp_path / "scripts"
    manifests.mkdir()
    (manifests / "requirements-security.txt").write_text(f"pip-audit==2.10.1\n{pin}\n")
    workflow = ROOT / ".github/workflows/workflows.yml"
    audit = jobs(workflow)["zizmor"]
    extractor = next(step for step in steps(audit) if "id: version" in step)
    command = textwrap.dedent(extractor.split("run: |\n", 1)[1])
    output = tmp_path / "output"
    result = subprocess.run(
        ["bash", "-e", "-c", command], cwd=tmp_path,
        env={**os.environ, "GITHUB_OUTPUT": str(output)},
        capture_output=True, text=True, timeout=15,
    )
    assert (result.returncode == 0) == bool(pin), result.stdout + result.stderr
    passes = [step for step in steps(audit) if "uses: zizmorcore/zizmor-action@" in step]
    assert len(passes) == 2
    for step in passes:
        assert "version: ${{ steps.version.outputs.version }}" in step
        assert "advanced-security: false" in step and "annotations: true" in step
        assert "config: .github/zizmor.yml" in step
    assert "persona: regular" in passes[0] and "min-confidence: medium" in passes[0]
    assert "persona: pedantic" in passes[1] and "min-severity: high" in passes[1]
    assert "min-confidence: high" in passes[1]
    if pin:
        assert output.read_text() == f"version={pin.split('==')[1]}\n"
    else:
        assert not output.exists()  # Never fall back to an unpinned latest version.


def test_workflow_audits_run_when_their_requirements_change() -> None:
    triggers = (ROOT / ".github/workflows/workflows.yml").read_text().split("\npermissions:", 1)[0]
    pr = triggers.split("  pull_request:", 1)[1]
    assert "- 'scripts/requirements-security.txt'" in pr


@pytest.mark.parametrize("workflow", ["workflows.yml", "links.yml"])
def test_whole_tree_workflow_runs_on_every_main_push(workflow: str) -> None:
    text = (ROOT / ".github/workflows" / workflow).read_text()
    push = text.split("\n  push:\n", 1)[1].split("\n  pull_request:", 1)[0]
    assert "- main" in push
    assert "paths:" not in push and "paths-ignore:" not in push


def test_dependabot_health_is_scheduled_read_only_and_gated() -> None:
    path = ROOT / ".github/workflows/dependabot-health.yml"
    text = path.read_text()
    assert "  schedule:" in text and "  workflow_dispatch:" in text
    assert "pull_request_target" not in text
    assert ": write" not in text
    job = jobs(path)["stale-pull-requests"]
    assert "pull-requests: read" in job
    assert "DEPENDABOT_MAX_OPEN_DAYS: ${{ vars.DEPENDABOT_MAX_OPEN_DAYS || '14' }}" in job
    assert "run: python3 scripts/check_dependabot_health.py" in job


def test_cpp_codeql_uses_the_real_build_instead_of_inferred_compiler_flags() -> None:
    codeql = jobs(ROOT / ".github/workflows/security.yml")["codeql"]
    assert "language: c-cpp\n            build-mode: manual" in codeql
    assert "language: actions\n            build-mode: none" in codeql
    assert "build-mode: ${{ matrix.build-mode }}" in codeql
    assert "if: matrix.build-mode == 'manual'" in codeql
    assert codeql.index("python3 scripts/build_codeql.py") < codeql.index("name: Analyze")
    assert codeql.index("--prepare-dependencies") < codeql.index("name: Initialize CodeQL")


def test_codeql_trap_cache_is_disabled_for_repeated_analyses() -> None:
    checked = []
    for path in WORKFLOWS:
        triggers = path.read_text().split("\npermissions:", 1)[0]
        if "  schedule:" not in triggers and "  workflow_dispatch:" not in triggers:
            continue
        for job in jobs(path).values():
            for step in steps(job):
                if "uses: github/codeql-action/init@" not in step:
                    continue
                overlay = "CODEQL_OVERLAY_DATABASE_MODE=none"
                assert job.index(overlay) < job.index("uses: github/codeql-action/init@")
                assert "if: matrix.build-mode == 'manual'" in next(s for s in steps(job) if overlay in s)
                assert "trap-caching: >-" in step
                policy = " ".join(step.split("trap-caching: >-", 1)[1].split())
                assert policy == (
                    "${{ matrix.language == 'c-cpp' && github.run_attempt == '1' && "
                    "(github.event_name == 'push' || (github.event_name == 'pull_request' && "
                    "(github.event.action == 'opened' || github.event.action == 'synchronize'))) }}"
                )
                checked.append(path.name)
    assert "security.yml" in checked


def test_run_blocks_do_not_interpolate_untrusted_input() -> None:
    unsafe = re.compile(r"\$\{\{\s*(?:inputs\.|github\.event\.|github\.(?:base|head)_ref)")
    for workflow, job, step in all_steps():
        run = step.split("run:", 1)[1] if "run:" in step else ""
        assert not unsafe.search(run), f"{workflow}:{job} interpolates untrusted input:\n{run}"


def test_packaging_steps_get_the_release_naming() -> None:
    """Every step that packs release assets packs them under the configured
    names, so the build job, the publish steps, the preflight and the release
    check agree on the NuGet id and the archive name."""
    packaging = [(job, step) for workflow, job, step in all_steps()
                 if re.search(r"package_release\.py|publish-release\.sh", step)]
    assert len(packaging) == 3
    for job, step in packaging:
        assert "NUGET_PACKAGE_ID: ${{ vars.NUGET_PACKAGE_ID }}" in step, job
        assert "RELEASE_ARCHIVE_BASENAME: ${{ vars.RELEASE_ARCHIVE_BASENAME }}" in step, job
    for workflow, job, step in all_steps():
        if re.search(r"preflight-credentials\.sh|check_release_needed\.py", step):
            assert "NUGET_PACKAGE_ID: ${{ vars.NUGET_PACKAGE_ID }}" in step, job


def test_publishing_secrets_are_step_scoped() -> None:
    for path in WORKFLOWS:
        text = path.read_text(encoding="utf-8")
        assert "secrets." not in text.split("\njobs:\n", 1)[0], path.name
        for name, job in jobs(path).items():
            job_env = re.search(r"^    env:\n((?:      .*\n)+)", job, re.MULTILINE)
            if job_env:
                secrets = set(re.findall(r"secrets\.([A-Z_]+)", job_env.group(1)))
                # Codecov's token is harmless (upload only) and gates a step.
                assert secrets <= {"CODECOV_TOKEN"}, f"{path.name}:{name} {secrets}"


@pytest.mark.parametrize("name", sorted(PUSHING_JOBS))
def test_both_publish_jobs_support_trusted_nuget_and_secret_fallback(name: str) -> None:
    job = jobs(ROOT / ".github/workflows/release.yml")[name]
    assert "      id-token: write" in job.split("    steps:", 1)[0]
    login = [step for step in steps(job) if "uses: NuGet/login@" in step]
    assert len(login) == 1
    assert "id: nuget-login" in login[0]
    assert "vars.NUGET_PUBLISH == 'true'" in login[0]
    assert "vars.NUGET_USER != ''" in login[0]
    assert "user: ${{ vars.NUGET_USER }}" in login[0]
    publish = next(step for step in steps(job) if "run: bash scripts/publish-release.sh" in step)
    assert "NUGET_API_KEY: ${{ steps.nuget-login.outputs.NUGET_API_KEY || secrets.NUGET_API_KEY }}" in publish
    assert job.index("uses: NuGet/login@") < job.index("run: bash scripts/publish-release.sh")
    if name == "auto-release":
        assert "steps.check.outputs.should_release == 'true'" in login[0]
        assert "steps.check.outputs.nuget_published != 'true'" in login[0]
    else:
        assert "steps.version.outputs.version_committed == 'true'" in login[0]
        assert "steps.version.outputs.already_released == 'true'" in login[0]


def test_oidc_permission_is_limited_to_publishing_jobs() -> None:
    for path in WORKFLOWS:
        assert "id-token: write" not in path.read_text().split("\njobs:\n", 1)[0]
        for name, job in jobs(path).items():
            if "id-token: write" in job:
                # GitHub Pages already uses OIDC independently of NuGet.
                assert (path.name == "release.yml" and name in PUSHING_JOBS) or (
                    path.name == "docs.yml" and name == "deploy")
    preflight = jobs(ROOT / ".github/workflows/release.yml")["release-preflight"]
    assert "NUGET_USER: ${{ vars.NUGET_USER }}" in preflight


def test_nuget_budget_is_shared_by_pr_and_both_release_modes():
    text = (ROOT / ".github/workflows/release.yml").read_text()
    assert "NUGET_MAX_PACKAGE_BYTES: ${{ vars.NUGET_MAX_PACKAGE_BYTES }}" in text.split("\njobs:\n")[0]
    workflow = jobs(ROOT / ".github/workflows/release.yml")
    assert 'scripts/check-nuget-package.sh "$NUPKG"' in workflow["build"]
    for mode in ("auto-release", "manual-release"):
        assert "bash scripts/publish-release.sh" in workflow[mode]


def test_script_only_changes_select_gated_shellcheck():
    path = ROOT / ".github/workflows/workflows.yml"
    triggers = path.read_text().split("\npermissions:", 1)[0]
    assert "      - '**/*.sh'" in triggers.split("  pull_request:", 1)[1]
    workflow = jobs(path)
    job = workflow["shellcheck"]
    assert "sha256sum -c -" in job
    assert "git ls-files -z '*.sh'" in job and "-S warning" in job
    assert "      - shellcheck" in workflow["pipeline-status"]


def test_native_preflight_and_explicit_conan_profiles():
    audit = jobs(ROOT / ".github/workflows/security.yml")["native-audit"]
    assert audit.index("--preflight") < audit.index("pip install") < audit.index("bootstrap-vcpkg")
    profile = "./scripts/linux-x86_64-gcc15.profile"
    settings = (ROOT / profile).read_text()
    assert settings.index("compiler=gcc") < settings.index("compiler.version=15") < settings.index("compiler.cppstd=20")
    assert '"c":"gcc-15","cpp":"g++-15"' in settings
    for source in [audit, (ROOT / ".github/workflows/release.yml").read_text(),
                   (ROOT / "scripts/publish-release.sh").read_text()]:
        assert "conan profile detect" not in source
        flags = f"-pr:b {profile} -pr:h {profile}"
        assert f"conan profile show {flags}" in source
        if source != audit:
            assert flags in source.split("conan create ", 1)[1]


def test_nuget_jobs_install_the_sdk_selected_by_global_json():
    workflow = jobs(ROOT / ".github/workflows/release.yml")
    for job, command in (("build", "check-nuget-package.sh"), ("auto-release", "publish-release.sh"),
                         ("manual-release", "publish-release.sh")):
        setup = workflow[job].split(command, 1)[0]
        assert "uses: actions/setup-dotnet@" in setup
        assert "global-json-file: global.json" in setup
