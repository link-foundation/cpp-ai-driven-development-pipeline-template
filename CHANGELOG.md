# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

Unreleased changes are kept as fragments in [changelog.d/](changelog.d/) and
collected here by the release pipeline.

## [0.2.19] - 2026-12-30

### Fixed
- Restore a shared Python resolution, keep CodeQL steps on one revision and apply the Dependabot cooldown to hooks and vcpkg.
- Keep terminal color codes out of GitHub API data so the status gate can identify hosted runner shortages.

### Changed
- Refresh CI tools and actions, use Secretlint's bundled rules and replace the local Benchmark port with the upstream vcpkg port.

## [0.2.18] - 2026-12-30

Maintenance release.

## [0.2.17] - 2026-12-30

Maintenance release.

## [0.2.16] - 2026-12-30

Maintenance release.

## [0.2.15] - 2026-12-30

Maintenance release.

## [0.2.14] - 2026-12-30

### Fixed
- Reject incomplete Dependabot and native audit results, surface manual release PR approval requirements, and prevent runner recovery from replaying unrelated failures.

## [0.2.13] - 2026-12-26

### Fixed
- Lint external shell scripts and reject missing Dependabot response pages.
- Report retired multi-ecosystem updates separately from overdue active updates.
- Pin Conan build and host settings, check audit access before native setup and disable overlays for traced CodeQL builds.

## [0.2.12] - 2026-12-16

### Fixed

- Require conclusive dependency graph checks and retain C++ coverage across renames.
- Separate Actions updates, retry transient npm installs and validate generated release commits and tags.

## [0.2.11] - 2026-12-02

### Fixed
- Keep CI checks for every main commit and harden GitHub retries, CodeQL caching and NuGet credential verification.

## [0.2.10] - 2026-11-23

### Fixed
- Check every annotation page when identifying jobs that GitHub could not hand to a hosted runner.

## [0.2.9] - 2026-11-22

### Fixed
- Require a nonempty workflow needs map with completed job results and ignore cancellation policy output from failed reads.

## [0.2.8] - 2026-11-20

### Fixed

- Retry truncated Doxygen archive downloads with bounded connection and transfer times.

## [0.2.7] - 2026-11-14

### Changed
- Update rc-config-loader to 5.0.0 for native ESM and TypeScript configuration loading, with integration coverage for CommonJS, ESM and TypeScript.
- Advance the vcpkg baseline to include the latest released tool and prevent older monthly releases from downgrading it.
- Track .NET SDK updates with Dependabot and align the npm engine floor with the pinned CLI.

## [0.2.6] - 2026-11-14

### Changed
- Update Python, Node.js, npm, CMake, Doxygen, CI runner images, Google Benchmark, CPM.cmake,
  the vcpkg baseline, pre-commit hooks and GitHub Actions to current releases.
- Lock Python and npm tool dependencies across platforms and enable Dependabot updates
  for npm, pre-commit and vcpkg.

## [0.2.5] - 2026-11-14

### Fixed
- Exempt Dependabot-authored PRs from changelog fragments and read both zizmor audit versions from the audited requirements file.

### Added
- A daily, read-only Dependabot health check that reports PRs older than a configurable 14-day review budget.

## [0.2.4] - 2026-11-13

### Fixed
- Run CI, coverage and documentation validation for Python requirements updates, including the CI tool upgrades proposed in Dependabot PR #21, and align the executable zizmor pins with the audited version.

### Fixed
- Reject NuGet packages above a configurable compressed byte budget during packaging, PR validation and immediately before publishing, with largest-entry diagnostics; identify HTTP 413 uploads as non-retryable.

## [0.2.3] - 2026-11-02

### Fixed
- Re-run a CI/CD Pipeline run automatically, at most twice, when a job was
  never acquired by a hosted runner (no steps, no runner, "not acquired"
  annotation), so a macOS capacity shortage on `main` no longer blocks the
  release until someone re-runs it by hand. Jobs that ran steps and failed
  are never re-run.
- Make the Pipeline Status gate name runner-acquisition failures as
  infrastructure failures instead of reporting them as code failures.

### Added
- Opt-in `MACOS_NON_BLOCKING` repository variable that runs the macOS test leg
  as a non-blocking, separately annotated signal.

## [0.2.2] - 2026-10-29

### Fixed
- Back off between every round of unanswered-link retries, respect the retry
  budget between requests, and keep final broken links from clearing the gate.
- Fail the Web Archive check when its expected lychee report is missing.

### Fixed
- Retain up to 100 waiting repository writers across release and Pages jobs
  with a shared concurrency group and `queue: max`.
- Validate the new queue field independently while keeping every other
  actionlint check enabled.

### Security
- Pin every remote workflow action to a reviewed full commit SHA and enforce
  the policy for all namespaces while Dependabot maintains updates.

### Security
- Fail Security on CodeQL findings, failed tool diagnostics, incomplete scans
  or missing SARIF, and retain reports for review.
- Trace the real C++20 build, consumers and Conan package test instead of
  inferring compiler flags and accepting partial extraction.
- Prebuild pinned external libraries outside the checkout before tracing,
  and explicitly discard benchmark iteration variables flagged by CodeQL.
- Audit the full Python CI dependency tree and resolved native dependencies
  on pull requests, main, schedules and manual runs, retaining coordinates
  and rejecting vulnerabilities or incomplete provider coverage.

## [0.2.1] - 2026-10-07

### Fixed
- Pin runner OS labels and the lychee/zizmor action hashes across all workflows,
  enforce the policies with tests, and configure Git's initial branch everywhere.
- Verify NuGet API-key package/glob and owner scope with both the temporary and
  original keys, reporting first-push and network uncertainty without claiming
  access even when the temporary key's rewritten glob verifies successfully.

### Added
- NuGet trusted publishing in automatic and instant releases, selected with
  `NUGET_USER`, with the existing API-key secret retained as a fallback.

## [0.2.0] - 2026-09-28

### Added
- C++ CI/CD pipeline (`.github/workflows/release.yml`) with the job graph of the link-foundation Rust, Python, JavaScript and PHP templates: change detection, release credential preflight, changelog and version checks, secrets scan, fresh-merge simulation, lint (clang-format, clang-tidy, cppcheck), a GCC/Clang/Apple Clang/MSVC test matrix, sanitizers, coverage, release script tests, packaging of every channel, automatic and manual releases, and a terminal pipeline status gate.
- Single-language (C++ at the root, tags `v1.2.3`) and multi-language (C++ under `cpp/`, tags `cpp_v1.2.3`) repository layouts.
- Distribution through the repository itself (`add_subdirectory`, git submodule, `FetchContent`, CPM.cmake), `find_package` after `cmake --install`, pkg-config, GitHub release assets, a vcpkg overlay port, Conan 2 and native NuGet packages, each checked by CI.
- Doxygen API reference built on every change and deployed to GitHub Pages, plus CodeQL, dependency review, broken link and workflow lint workflows.
- `scripts/rename_project.py` to rename the placeholder package after creating a repository from the template.
