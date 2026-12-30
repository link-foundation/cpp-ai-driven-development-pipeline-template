# CI/CD

The pipeline is seven workflows. `release.yml` (**CI/CD Pipeline**) builds,
tests and releases; four others check documentation, security, links and
the workflows themselves, `rerun-infrastructure-failures.yml` re-runs
jobs GitHub could not give a runner, and `dependabot-health.yml` monitors
overdue dependency updates. Every workflow ends with a **Pipeline Status** job,
the one check to require in the branch protection of `main`.

The job graph, triggers, release model and hardening are the same as in the
[Rust](https://github.com/link-foundation/rust-ai-driven-development-pipeline-template),
[Python](https://github.com/link-foundation/python-ai-driven-development-pipeline-template),
[JavaScript](https://github.com/link-foundation/js-ai-driven-development-pipeline-template)
and [PHP](https://github.com/link-foundation/php-ai-driven-development-pipeline-template)
templates, which follow the
[CI/CD best practices](https://github.com/link-assistant/hive-mind/blob/main/docs/CI-CD-BEST-PRACTICES.md).
The file-by-file comparison is in
[docs/case-studies/issue-1/CICD-COMPARISON.md](case-studies/issue-1/CICD-COMPARISON.md).

## CI/CD Pipeline (release.yml)

Triggers: pull requests, pushes to `main`, and `workflow_dispatch` (manual
release).

| Job | Runs on | What it does |
| --- | --- | --- |
| Detect Changes | PRs | `detect_code_changes.py`: did code, C++ sources or docs change? Markdown, `docs/`, `changelog.d/` and `experiments/` are not code. |
| Validate Documentation | main, manual runs, PRs with docs changes | `check-required-docs.sh`: README, CONTRIBUTING and the changelog exist and keep the sections other documents link to. |
| Release Preflight | always | `preflight-credentials.sh`: checks credentials and reports verified, refused or unknown access (advisory on PRs, refusals block releases). |
| Changelog Fragment Check | PRs with code changes | `check_changelog_fragment.py`: the PR adds a fragment to `changelog.d/`; PRs authored by `dependabot[bot]` are exempt. |
| Version Modification Check | PRs | `check_version_modification.py`: the PR does not edit the version by hand. |
| Secrets Scan | PRs, pushes | secretlint over the tracked files. |
| Fresh Merge Simulation | PRs with code changes | merges the latest base branch and builds and tests the result (`dev` preset). |
| Lint and Format Check | main, manual runs, PRs with code changes | clang-format, clang-tidy and cppcheck (`lint_cpp.py`) at the versions pinned in `scripts/requirements-ci.txt`; file size limits across the tracked tree. |
| Test | main, manual runs, PRs with code changes | GCC and Clang on Ubuntu, Apple Clang on macOS, MSVC on Windows; `dev` (Debug) and `release` (Release + benchmarks) workflow presets; `check_consumers.py` builds every consumer example. |
| Sanitizers | main, manual runs, PRs with code changes | the tests under AddressSanitizer and UndefinedBehaviorSanitizer (`asan` preset). |
| Release Script Tests | main, manual runs, PRs with code changes | pytest over `scripts/tests`. |
| Code Coverage | main, manual runs, PRs with C++ changes | `coverage` preset and gcovr with a 90 % line floor (`gcovr.cfg`); uploads to Codecov when `CODECOV_TOKEN` is set. |
| Build Packages | lint, test, sanitizers and script tests passed | every release asset (`package_release.py`), a real NuGet restore, `conan create`, and a real `vcpkg install` of the rendered port; uploads the assets as an artifact. |
| Auto Release | pushes to `main` | see [Release flow](#release-flow). |
| Instant Release | manual, `instant` | bumps the chosen version part and publishes. |
| Create Changelog PR | manual, `changelog-pr` | opens a PR that adds a fragment for the chosen bump. |
| Pipeline Status | always | fails when any needed job failed or was cancelled (`check-pipeline-status.sh`); names jobs that never got a hosted runner (see [Runner-acquisition failures](#runner-acquisition-failures)). |

Long steps run under `run-with-budget-warning.sh`: it warns at 70 % of the
step's time budget and stops the step when the budget runs out, so a hang
fails with a clear message before the job timeout.

### Design rules

- **Least privilege**: the workflow default is `contents: read`; only the
  jobs that push, release or deploy get write scopes.
- **No credentials in branch code**: `persist-credentials: false` on every
  checkout except the release jobs that push, and publishing secrets are set
  on the steps that need them, never at the workflow level (CMake runs
  arbitrary code of the branch).
- **Pinned actions**: every remote action uses a full commit hash and Docker
  images use digests. Zizmor enforces this without namespace exemptions;
  Dependabot proposes updates to the pins.
- **Explicit runner images**: all seven workflows use `ubuntu-26.04`; the
  compiler matrix also uses `macos-26` and `windows-2025`. These labels fix
  the OS generation while GitHub continues updating tools within the images.
  Policy tests reject floating `-latest` runner labels and require the Git
  initial-branch environment configuration before checkout in every workflow.
- **Job-scoped concurrency**: checks group pushes by commit SHA and manual,
  scheduled and PR lifecycle events such as ready-for-review by run ID.
  PR synchronize events share a group per PR and replace older synchronize
  checks. Job and matrix suffixes keep their checks independent. Release,
  changelog and Pages writers share `repository-main-write` with
  `cancel-in-progress: false` and `queue: max`, retaining up to 100 waiting
  jobs. Push recovery remains bounded and never force-pushes.
- **Whole-tree validation**: main and manual runs validate the checked-out
  tree. PRs use changed paths to decide which checks to run. A push that
  leaves an existing defect in the tree still reports the failure.
- **`!cancelled()` instead of `always()`** on jobs that need skipped jobs
  ([actions/runner#491](https://github.com/actions/runner/issues/491)), so
  a cancelled run cancels them too.
- **Fail before building**: the credential preflight runs in parallel with
  the build, and releases need it to pass.

## Release flow

1. Every pull request with code changes adds a changelog fragment,
   `changelog.d/*.md`, whose front matter sets the bump (`major`, `minor` or
   `patch`). Dependabot PRs are exempt by author login, independently of the
   actor who triggers or reruns CI. These updates do not trigger a new release
   on their own; the next fragment-driven release includes them.
   See [CONTRIBUTING.md](../CONTRIBUTING.md#changelog-management).
2. When the pull request is merged, **Auto Release** runs after **Build
   Packages** and **Release Preflight** passed:
   1. `get_bump_type.py` takes the highest bump of the pending fragments.
   2. `check_release_needed.py` decides whether to release. Without fragments
      it checks that the current version was fully published (the GitHub
      release and, with `NUGET_PUBLISH=true`, the NuGet package) and re-runs
      the publication for the same version when something is missing, so a
      release that failed half-way heals on the next push.
   3. `version_and_commit.py` bumps `project(VERSION)` in `CMakeLists.txt`
      and `vcpkg.json` (`bump_version.py`), moves the fragments into
      `CHANGELOG.md` (`collect_changelog.py`), commits, tags (`v1.2.3`, or
      `cpp_v1.2.3` in a multi-language repository) and pushes.
   4. `publish-release.sh` builds the assets from the tag, pushes to NuGet
      and the Conan remote when configured, then creates the GitHub release
      (`create_github_release.py`). Each step skips what is already
      published, so re-runs are safe.
      When `NUGET_USER` is set, the publishing job first obtains a temporary
      API key through hash-pinned `NuGet/login`. Only the automatic and
      instant publishing jobs receive `id-token: write`. When `NUGET_USER`
      is unset, the existing `NUGET_API_KEY` secret remains the fallback.
3. A release can also be started from the Actions tab (**CI/CD Pipeline** →
   **Run workflow**): `instant` releases the chosen bump immediately, and
   `changelog-pr` opens a pull request with a fragment first.

For a manual request, review the generated PR and have a writer select
**Approve workflows to run** if prompted. The creation job checks the PR
number and exact head for CI/CD Pipeline, Docs and Security registration
over one minute. Missing, unsuccessful or approval-blocked validation fails
the job. A successful registration still requires waiting for passing checks.
For unattended registration, install a GitHub App on this repository with
Contents and Pull requests write access. Set variable `RELEASE_PR_APP_CLIENT_ID`
and secret `RELEASE_PR_APP_PRIVATE_KEY`. Otherwise the job uses `GITHUB_TOKEN`
and leaves approval to a writer.

The channels and the assets are described in
[distribution.md](distribution.md).

## Documentation

`docs.yml` (**Docs**) runs Doxygen on every push and pull request. The
`Doxyfile` sets `WARN_IF_UNDOCUMENTED` and `WARN_AS_ERROR =
FAIL_ON_WARNINGS`, so an undocumented public symbol, an undocumented
parameter or a broken reference fails the pull request. The input is
`include/` and `docs/mainpage.md` (the main page), and the version comes from
`CMakeLists.txt`.

The HTML and the XML (for Sphinx with Breathe, or other generators) are kept
as the `api-reference` workflow artifact. To publish the HTML to GitHub
Pages:

1. Settings → Pages → Source: **GitHub Actions**.
2. Set the repository variable `DEPLOY_GITHUB_PAGES` to `true`.

Pushes to `main` then deploy to `https://<owner>.github.io/<repo>/`. In a
multi-language repository the reference is published under `/cpp/` with a
redirect from the root. A Pages site has a single source, so when another
language also publishes Pages, build every site into one artifact in one
workflow instead.

Locally: `doxygen Doxyfile` (output in `docs/api/`), or build the
`my_package_docs` CMake target.

## Other workflows

| Workflow | Triggers | Checks |
| --- | --- | --- |
| `security.yml` (**Security**) | PRs, main pushes, weekly, manual | Fatal CodeQL SARIF gate for C/C++ and workflows; full Python/native dependency audits; additional PR dependency review. |
| `links.yml` (**Broken Link Checker**) | main pushes, manual, PRs with link-related changes | lychee, a re-check of links that never answered, and a Web Archive fallback. `.lycheeignore` lists the exceptions. |
| `workflows.yml` (**Workflows**) | main pushes, manual, PRs with workflow, shell or audit-tooling changes | checksum-pinned ShellCheck at warning severity for tracked shell scripts outside archived evidence, actionlint, independent concurrency queue validation and zizmor; every remote action uses a full commit SHA (Docker uses a digest). |
| `rerun-infrastructure-failures.yml` (**Rerun Infrastructure Failures**) | a CI/CD Pipeline run completed as failed or cancelled | re-runs the run's failed jobs when a job never got a hosted runner, at most until attempt 3. See below. |
| `dependabot-health.yml` (**Dependabot Health**) | daily at 07:23 UTC, manual | fails when an open Dependabot PR is older than the configured review budget (14 days by default). |

Conan packaging, publication and native graph resolution use
`scripts/linux-x86_64-gcc15.profile` for both build and host on Ubuntu x64.
The profile selects GCC 15 and G++ 15 for CMake, C++20 and libstdc++11.
Each entry point prints both resolved profiles before use.

The C++ CodeQL job disables database overlays and traces the real C++20 release build, all five consumer
examples and Conan's package test in both repository layouts. Workflow analysis
uses build mode `none`. Pinned external libraries are built outside the
checkout before CodeQL initialization; the traced build compiles project
sources with their real SYSTEM dependency headers. Compiler inference previously
selected C++17 and left incomplete extraction; manual compilation supplies the
actual flags and headers. First-attempt C++ pushes to main can save the TRAP
cache, and first-attempt PR open and synchronize runs can restore it.
Scheduled, manual, ready-for-review, reopened and repeated attempts analyze
the tree with TRAP caching disabled.
The security workflow retains CodeQL SARIF and requires explicit successful
invocations, complete reports and no findings at any result level. Failed or
unknown execution state and warning/error tool diagnostics fail the job and
the terminal Pipeline Status. Analysis/upload success alone is insufficient.

Full audits run independently of dependency review. `pip-audit --strict`
resolves all pinned CI/audit requirements and their transitive dependencies;
its JSON validator rejects findings, skipped packages and incomplete reports.
The native audit resolves the Conan host/build graphs, CMake test/benchmark
dependencies and every vcpkg manifest feature, including transitive build
helpers, plus the CPM consumer's pinned bootstrap version and integrity hash.
It retains raw graphs, exact vcpkg versions/port revisions, a provider
SBOM and coverage status under `security-reports/`. No packages are compiled.

ConanCenter's supported audit provider requires a free token from
[Conan Audit](https://audit.conan.io/register). Configure the Actions secret
`CONAN_AUDIT_PROVIDER_TOKEN_CONANCENTER`. Without it, PRs explicitly warn and
record **inventory-only** after resolving all coordinates. Main, weekly and manual runs fail before native tool setup with
setup instructions. This permits reviewing a new template before an owner
configures the provider. With credentials, provider refusals, unresolved or
unknown packages (including unsupported vcpkg helpers or CPM), missing verdicts and
vulnerabilities fail on every event. A missing token never produces a clean
verdict. The native NuGet package declares no dependencies, verified in the
packaging tests; adding NuGet dependencies requires a locked restore with
transitive auditing and warnings as errors.

The pinned actionlint 1.7.12 predates `queue`. Before linting, the helper
`check_workflow_concurrency.py --actionlint-compat` validates block-style queue
placement, literal values and cancellation compatibility, then comments out
only those validated lines in the disposable checkout. Every other line goes
unchanged to actionlint, including unsupported inline/quoted queue forms.
No diagnostic category is suppressed; shell checks remain enabled.
Dependabot maintains action pins.

Both zizmor audit passes use `zizmorcore/zizmor-action` with the pin read from
`scripts/requirements-security.txt`. This is generated from the security input, so
Dependabot updates the executable and audited versions together. Requirements
changes also trigger **Workflows**, exercising the newly selected linter.

### Dependabot health

**Dependabot Health** lists every page of open PRs and checks those authored
by `dependabot[bot]`, regardless of their CI status. PRs open for more than
14 days fail the job with their number, title, URL and a reminder to review
and merge current updates or close obsolete ones. Rebases and updates do not
reset the creation date. Set the repository variable
`DEPENDABOT_MAX_OPEN_DAYS` to a positive integer to change the budget.
Exactly the configured age is still allowed. An empty page is valid, but a
response with no pages fails. With `--config .github/dependabot.yml`, overdue
multi-ecosystem updates get a notice to review and close when the generated
title and branch agree and the configured group has disappeared. Unknown
configurations and reported conflicts retain the age gate. Omit `--config`
to enforce the budget for every PR. More than two unfinished Dependabot
rebase banners fail independently of age or group retirement. API failures, malformed responses
and invalid configuration fail explicitly rather than reporting a healthy backlog.

The daily/manual workflow uses only `contents: read` and `pull-requests: read`,
never executes bot branch code, and never modifies or merges PRs. It runs from
the default branch once this workflow is merged. For a read-only local check,
install the pinned CI requirements and run
`python3 scripts/check_dependabot_health.py --repository owner/repo --config .github/dependabot.yml` with
an authenticated `gh`; `--max-open-days` overrides the budget. Set
`CI_VERBOSE=true` for per-PR age diagnostics (off by default).

The dependency review needs the dependency graph: enable it in Settings →
Advanced Security → **Dependency graph**. Only an explicit disabled-setting response
skips review on pull requests. Main and scheduled checks require the graph.
Inconclusive comparisons fail after three attempts. Set `DEPENDENCY_REVIEW_VERBOSE=true`
to log failed response bodies.

### Runner-acquisition failures

When GitHub runs out of hosted capacity (macOS arm64 is the usual case; such
runs carry the notice "Due to capacity constraints, jobs targeting macOS arm64
runners may experience longer queue times"), it gives up on a queued job with
the annotation "The job was not acquired by Runner of type hosted even after
multiple attempts". The job ends `cancelled` (sometimes `failure`) with no
steps and no runner. No code ran, yet **Build Packages** needs every test leg
to succeed, so a push to `main` would not release until someone clicked
"Re-run failed jobs" ([issue #19](https://github.com/link-foundation/cpp-ai-driven-development-pipeline-template/issues/19)).

`scripts/unacquired_jobs.py` recognises such a job by all three signals: a
`cancelled`/`failure` conclusion, no steps and no runner, and the "was not
acquired by Runner" annotation. The annotation keeps a queued job that a newer
push or a person cancelled from counting; a job that ran steps never counts.

- **Pipeline Status** stays red, because nothing was tested, but adds a
  `Hosted runner not acquired` error naming the jobs and the cause. It reads
  the run's jobs with `actions: read` and `checks: read` and only when the
  gate already fails; API errors become a warning.
- **Rerun Infrastructure Failures** runs after every failed or cancelled
  CI/CD Pipeline run. Recovery requires a complete count of distinct job IDs.
  Every failure or cancellation must be an unacquired job, except a Pipeline
  Status failure whose aggregate step and diagnostic identify those jobs.
  The helper checks the live attempt and newest run for the workflow, branch
  and event before each write. Only then does it run
  `gh run rerun <run> --failed`, which also re-runs the jobs that depend on
  it (Build Packages, Auto Release, Pipeline Status). Attempts 1 and 2 are
  re-run; attempt 3 fails the workflow with the manual command instead. It
  checks out only the default branch and runs nothing from the triggering
  run. The GitHub CLI helper disables color for captured output so ANSI
  escapes cannot corrupt JSON. API reads retry transient failures, and the rerun request
  itself retries server or connection failures. `CI_VERBOSE=true` (repository
  variable) prints retry timing and each candidate job.
- **Optional non-blocking macOS**: when macOS coverage is not needed to
  release, set the repository variable `MACOS_NON_BLOCKING=true`. The macOS
  test leg then runs with `continue-on-error`, so a failure (or a missing
  runner) no longer blocks Build Packages; because `needs.test.result` then
  reports success, the leg adds its own `Non-blocking macOS leg failed`
  warning. The default keeps macOS blocking.

Manual workaround, for example after the third attempt:
`gh run rerun <run-id> --failed --repo <owner>/<repo>`.

## Variables and secrets

Publishing credentials are optional; native security auditing requires the
provider token above. See the table in the
[README](../README.md#configuration). The credential preflight reports each
configured channel on pull requests and fails releases on refused credentials
or when no credential could be verified. An unknown channel does not block a
release if another channel was verified; it is never counted as verified:

- **NuGet API key**: looks up a published version in the public flat-container
  index, then sends the original API key on
  `GET /api/v2/verifykey/{id}/{version}` to evaluate its push scopes, package
  glob and owner. HTTP 200 verifies scope and HTTP 401/403 refuses the key.
  An unpublished package, HTTP 404, malformed responses, rate limits and
  transport errors report `unknown`. The actual upload determines whether
  publishing succeeded. `NUGET_FLAT_CONTAINER_URL` and `NUGET_GALLERY_URL`
  can override the endpoints for testing.
- **NuGet trusted publishing**: `NUGET_USER` takes priority, even when an old
  API-key secret exists. Preflight reports the mode and `unknown`, because
  the OIDC exchange runs later in the publishing job. A login failure stops
  that job; it does not silently switch to the secret. See
  [setup instructions](distribution.md#nuget).
- **Conan**: logs in to `CONAN_REMOTE_URL` with `CONAN_LOGIN_USERNAME` and
  `CONAN_PASSWORD`; a refused login fails, while a successful login is
  `unknown` because the API offers no dry-run upload.
- **GitHub**: tries to create an invalid ref with the workflow's
  `GITHUB_TOKEN`; the validation error (422) proves write access without
  writing anything.

Set `PREFLIGHT_VERBOSE=true` for HTTP status/URL diagnostics; headers and
response bodies containing keys are never printed.

## Running the checks locally

```bash
cmake --workflow --preset dev                 # Test (Debug)
cmake --workflow --preset release             # Test (Release)
cmake --workflow --preset asan                # Sanitizers
cmake --workflow --preset coverage && gcovr --object-directory build/coverage
cmake --preset lint && python3 scripts/lint_cpp.py
python3 scripts/check_consumers.py            # consumer examples
python3 -m pytest scripts/tests               # Release Script Tests
python3 scripts/check_workflow_concurrency.py # queue policy (before actionlint)
python3 -m pip install -r scripts/requirements-security.txt
python3 -m pip_audit --strict -r scripts/requirements-ci.txt -r scripts/requirements-security.txt
python3 scripts/audit_native_dependencies.py  # Conan profile, vcpkg and provider token required
python3 scripts/package_release.py --out-dir dist --nuget   # Build Packages
bash scripts/check-required-docs.sh           # Validate Documentation
doxygen Doxyfile                              # Docs
```

## Dependency manifest changes

The change detector treats `requirements*.txt` as code within the C++ project
and shared `scripts/` or `.github/` directories. These updates enable the test
matrix, lint, sanitizers, release script tests, packaging, coverage, and
documentation validation so pinned tool upgrades are exercised. The Security
workflow already audits dependency updates independently of this detector.
Documentation and experiment folders remain excluded, as do unrelated language
roots when the C++ project lives under `cpp/`. Ordinary `.txt` files do not
trigger builds.
