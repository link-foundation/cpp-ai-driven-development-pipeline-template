# Dependency maintenance

CI uses Python 3.15.3, CMake 4.5.2, the explicit current GA hosted images,
Doxygen 1.19.0, and the tool versions in `scripts/requirements-*.in`.
The CMake consumer floor is 3.25 (the first version with the workflow presets
and FetchContent SYSTEM support we use); the policy range is tested through
4.5. The library still requires C++20.

## Python resolution

The `.in` files are the direct dependency inputs. Generated `.txt` files
include `constraints.txt`, a complete universal resolution for Python 3.15
on Linux, macOS and Windows. Every pip install of an existing requirements
file therefore uses the same transitive versions. Do not edit the generated
files independently. Install the tools with:

```bash
python3 -m pip install -r scripts/requirements-ci.txt -r scripts/requirements-security.txt -r scripts/requirements-toolchain.txt
```

After changing the direct pins, regenerate with the pinned uv version:

```bash
uv pip compile --upgrade --universal --python-version 3.15 scripts/requirements-ci.in scripts/requirements-security.in scripts/requirements-toolchain.in --no-header --output-file scripts/constraints.txt
for group in ci security toolchain; do
  uv pip compile --no-deps --no-header "scripts/requirements-$group.in" --output-file "scripts/requirements-$group.txt"
  # Insert the shared constraints before the generated pins.
  sed -i "1i# Generated from requirements-$group.in; see docs/dependencies.md.\n-c constraints.txt" "scripts/requirements-$group.txt"
done
```

Run `python3 -m pytest scripts/tests` and audit the committed resolution:

```bash
python3 -m pip_audit --strict -r scripts/requirements-ci.txt -r scripts/requirements-security.txt -r scripts/requirements-toolchain.txt --format=json --output=build/pip-audit.json
python3 scripts/check_python_audit.py build/pip-audit.json
```

## Native dependencies and audits

GoogleTest and Google Benchmark versions and source hashes live in
`cmake/Dependencies.cmake`; the CPM consumer pins its bootstrap script and
hash. `vcpkg.json` pins the registry baseline. Native build tools resolved
through Conan and vcpkg are included in the Security workflow's reports.
CI installs CMake directly from its upstream release. The audit checks that
vcpkg resolves the same GoogleTest and Benchmark versions as FetchContent. No compatibility policy override is used to make
outdated dependencies build.

Conan's supported audit provider requires a free registered account and the
repository secret `CONAN_AUDIT_PROVIDER_TOKEN_CONANCENTER`, obtained at
https://audit.conan.io/register. Without it, pull requests retain resolved
coordinates and warn with an **inventory-only** verdict. Main, scheduled and
manual runs fail before native tool setup with registration instructions. A passing pull
request is not evidence of a completed native vulnerability audit. Unknown
coordinates, findings and provider errors always fail. Do not suppress this
gate to make the default branch green.

## Automated updates

Dependabot covers Actions at `/`, all Python inputs/resolutions in `/scripts`,
pre-commit, npm, vcpkg, NuGet and the .NET SDK in `global.json` at `/`.
There are no managed projects or NuGet dependency manifests to update separately.
The vcpkg baseline includes the 2026-11-30 tool; monthly tags through 2026.10.16
are excluded from automated updates because they predate it. Newer monthly
releases remain eligible. CMake archive pins, CPM,
Doxygen, Python and the hosted image labels require periodic release review;
Dependabot has no manager that updates these literals. Historical case
studies and saved investigation logs intentionally retain original versions.

See the [registry comparisons](../dev/log/issues/86/pulls/87/DEPENDENCIES.md)
for the current pins and distribution constraints. Keep the CodeQL steps
grouped so initialization and analysis read the same configuration format.

## Credential scanner

Node and npm versions are declared in `.node-version` and `package.json`.
Use `npm ci --ignore-scripts` and `npm test` to exercise the scanner and scan
the repository. Secretlint 15 bundles the recommended preset and loads
JSON, YAML, CommonJS, ESM and TypeScript configurations directly. Its CLI
ignores synthetic placeholders with long character runs. Detection fixtures
use varied synthetic text and assert that diagnostics mask it.

Run `npm audit --audit-level=low` for the scanner. The npm CLI distribution
has a [separate audit](../dev/log/issues/86/pulls/87/NPM-CLI.md). Project
overrides cannot patch packages bundled inside the published CLI.
