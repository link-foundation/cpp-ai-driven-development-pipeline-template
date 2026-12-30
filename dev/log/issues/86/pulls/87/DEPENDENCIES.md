# Registry comparisons on 2026-12-30

Baseline 99099a2 includes the nine merged updates. Commas show conflicting pins across inputs and generated files. Latest means stable. See [the investigation](README.md) and [CLI bundle](NPM-CLI.md).

## PyPI and universal constraints

| Dependency | Before | Latest | Selected |
| --- | --- | --- | --- |
| boolean-py | 5.0 | 5.0 | 5.0 |
| cachecontrol | 0.15.0 | 0.15.0 | 0.15.0 |
| certifi | 2026.11.20 | 2026.11.20 | 2026.11.20 |
| cfgv | 3.5.0 | 3.5.0 | 3.5.0 |
| charset-normalizer | 3.5.3 | 3.5.3 | 3.5.3 |
| clang-format | 23.1.8 | 23.1.8 | 23.1.8 |
| clang-tidy | 23.1.7 | 23.1.8 | 23.1.8 |
| colorama | 0.4.6 | 0.4.6 | 0.4.6 |
| colorlog | 6.12.0 | 6.12.0 | 6.12.0 |
| conan | 2.35.0 | 2.36.0 | 2.36.0 |
| cppcheck | 1.5.3 | 1.5.3 | 1.5.3 |
| cyclonedx-python-lib | 11.14.0 | 11.14.0 | 11.14.0 |
| defusedxml | 0.7.1 | 0.7.1 | 0.7.1 |
| distlib | 0.4.5 | 0.4.5 | 0.4.5 |
| distro | 1.9.0 | 1.9.0 | 1.9.0 |
| fasteners | 0.20 | 0.20 | 0.20 |
| filelock | 4.7.0 | 4.7.0 | 4.7.0 |
| gcovr | 8.9 | 8.9 | 8.9 |
| identify | 2.6.20 | 2.6.20 | 2.6.20 |
| idna | 3.20,3.22 | 3.22 | 3.22 |
| importlib-metadata | 10.2.0 | 10.2.0 | 10.2.0 |
| iniconfig | 2.3.1 | 2.3.1 | 2.3.1 |
| jinja2 | 3.1.6 | 3.1.6 | 3.1.6 |
| license-expression | 30.4.4 | 30.4.4 | 30.4.4 |
| lxml | 6.1.3,6.2.1 | 6.2.1 | 6.2.1 |
| markdown-it-py | 4.4.0 | 4.4.0 | 4.4.0 |
| markupsafe | 3.0.4 | 3.0.4 | 3.0.4 |
| mdurl | 0.1.2 | 0.1.2 | 0.1.2 |
| msgpack | 1.2.4 | 1.2.4 | 1.2.4 |
| ninja | 1.13.2 | 1.13.2 | 1.13.2 |
| nodeenv | 1.12.0 | 1.12.0 | 1.12.0 |
| packageurl-python | 0.17.6 | 0.17.6 | 0.17.6 |
| packaging | 26.3,26.4 | 26.4 | 26.4 |
| patch-ng | 1.19.1 | 1.19.1 | 1.19.1 |
| pip | 26.3.1 | 26.3.1 | 26.3.1 |
| pip-api | 0.0.35 | 0.0.35 | 0.0.35 |
| pip-audit | 2.10.1 | 2.10.1 | 2.10.1 |
| pip-requirements-parser | 32.0.1 | 32.0.1 | 32.0.1 |
| platformdirs | 4.14.5,4.16.0 | 4.16.0 | 4.16.0 |
| pluggy | 1.7.0 | 1.7.0 | 1.7.0 |
| pre-commit | 4.7.0 | 4.7.0 | 4.7.0 |
| pre-commit-hooks | 6.0.0 | 6.0.0 | 6.0.0 |
| py-serializable | 2.2.0 | 2.2.0 | 2.2.0 |
| pygments | 2.21.0 | 2.21.1 | 2.21.1 |
| pyparsing | 3.3.4 | 3.3.4 | 3.3.4 |
| pytest | 9.2.0 | 9.2.0 | 9.2.0 |
| python-discovery | 1.9.15,1.9.5 | 1.9.16 | 1.9.16 |
| pyyaml | 6.0.3,6.0.5 | 6.0.5 | 6.0.5 |
| requests | 2.34.2 | 2.34.2 | 2.34.2 |
| rich | 15.0.0 | 15.0.0 | 15.0.0 |
| ruamel-yaml | 0.19.1 | 0.19.1 | 0.19.1 |
| sortedcontainers | 2.4.0 | 2.4.0 | 2.4.0 |
| tomli | 2.5.0 | 2.5.0 | 2.5.0 |
| tomli-w | 1.2.0 | 1.2.0 | 1.2.0 |
| truststore | 0.10.5 | 0.10.5 | 0.10.5 |
| urllib3 | 2.8.0,2.8.1 | 2.8.1 | 2.8.1 |
| uv | 0.14.0 | 0.14.0 | 0.14.0 |
| virtualenv | 21.15.6,21.19.0 | 21.19.0 | 21.19.0 |
| zipp | 4.1.2 | 4.1.2 | 4.1.2 |
| zizmor | 1.33.1 | 1.34.0 | 1.34.0 |

## npm registry and scanner lock

| Dependency | Before | Latest | Selected |
| --- | --- | --- | --- |
| @secretlint/config-creator | 14.1.0 | 15.5.0 | 15.5.0 |
| @secretlint/config-loader | 14.1.0 | 15.5.0 | 15.5.0 |
| @secretlint/core | 14.1.0 | 15.5.0 | 15.5.0 |
| @secretlint/formatter | 14.1.0 | 15.5.0 | 15.5.0 |
| @secretlint/node | 14.1.0 | 15.5.0 | 15.5.0 |
| @secretlint/profiler | 14.1.0 | 15.5.0 | 15.5.0 |
| @secretlint/resolver | 14.1.0 | 15.5.0 | 15.5.0 |
| @secretlint/secretlint-rule-preset-recommend | 13.1.0 | 13.1.0 | No longer in scanner tree |
| @secretlint/source-creator | 14.1.0 | 15.5.0 | 15.5.0 |
| @secretlint/types | 14.1.0 | 15.5.0 | 15.5.0 |
| @secretlint/walker | 14.1.0 | 15.5.0 | 15.5.0 |
| @textlint/regexp-string-matcher | 2.0.4 | 2.0.4 | 2.0.4 |
| argparse | 3.0.5 | 3.0.5 | 3.0.5 |
| binaryextensions | 6.11.0 | 6.11.0 | No longer in scanner tree |
| boundary | 2.0.0 | 2.0.0 | 2.0.0 |
| debug | 4.4.3 | 4.4.3 | 4.4.3 |
| editions | 6.22.0 | 6.22.0 | No longer in scanner tree |
| istextorbinary | 9.5.0 | 9.5.0 | No longer in scanner tree |
| js-yaml | 5.5.0 | 5.6.2 | 5.6.2 |
| json5 | 2.2.3 | 2.2.3 | 2.2.3 |
| ms | 2.1.3 | 2.1.3 | 2.1.3 |
| picomatch | 4.0.7 | 4.0.7 | 4.0.7 |
| rc-config-loader | 5.0.0 | 5.0.1 | 5.0.1 |
| secretlint | 14.1.0 | 15.5.0 | 15.5.0 |
| structured-source | 4.0.0 | 4.0.0 | 4.0.0 |
| textextensions | 6.11.0 | 6.11.0 | No longer in scanner tree |
| version-range | 4.15.0 | 4.15.0 | No longer in scanner tree |
| npm | 12.2.2 | 12.2.3 | 12.2.3 |

## GitHub releases, tags and official toolchain indexes

| Dependency | Before | Latest | Selected |
| --- | --- | --- | --- |
| actions/checkout | v7.0.1 | v7.0.1 | v7.0.1 |
| actions/setup-node | v7.2.0 | v7.2.0 | v7.2.0 |
| lukka/get-cmake | v4.5.1 | v4.5.2 | v4.5.2 |
| actions/setup-python | v7.1.0 | v7.1.0 | v7.1.0 |
| codecov/codecov-action | v7.1.1 | v7.2.0 | v7.2.0 |
| actions/setup-dotnet | v6.1.0 | v6.1.0 | v6.1.0 |
| actions/upload-artifact | v7.0.2 | v7.0.2 | v7.0.2 |
| NuGet/login | v1.2.0 | v1.2.0 | v1.2.0 |
| actions/create-github-app-token | v3.5.0 | v3.5.0 | v3.5.0 |
| peter-evans/create-pull-request | v8.1.3 | v8.1.5 | v8.1.5 |
| actions/upload-pages-artifact | v5.0.0 | v5.0.1 | v5.0.1 |
| actions/configure-pages | v6.0.0 | v6.0.0 | v6.0.0 |
| actions/deploy-pages | v5.0.1 | v5.0.1 | v5.0.1 |
| github/codeql-action | v4.39.3,v4.39.7 | v4.39.7 | v4.39.7 |
| actions/dependency-review-action | v5.0.1 | v5.0.1 | v5.0.1 |
| zizmorcore/zizmor-action | v0.9.2 | v0.10.0 | v0.10.0 |
| lycheeverse/lychee-action | v2.9.0 | v2.9.0 | v2.9.0 |
| node | 26.13.1 | v26.15.1 | v26.15.1 |
| dotnet | 11.0.101 | 11.0.101 | 11.0.101 |
| microsoft/vcpkg | 4702e381dbbd9b54d3f7e1eb565cd8981c1814cd | 2286dbe05feeedd2b5b9961eaec3479548343dc2 | 2286dbe05feeedd2b5b9961eaec3479548343dc2 |
| pre-commit/pre-commit-hooks | v6.0.0 | v6.0.0 | v6.0.0 |
| pre-commit/mirrors-clang-format | v23.1.8 | v23.1.8 | v23.1.8 |
| google/googletest | v1.18.0 | v1.18.0 | v1.18.0 |
| google/benchmark | v1.10.0 | v1.10.0 | v1.10.0 |
| cpm-cmake/CPM.cmake | v0.43.2 | v0.43.2 | v0.43.2 |
| microsoft/vcpkg-tool | 2026-10-29 | 2026-11-30 | 2026-11-30 |
| rhysd/actionlint | v1.7.12 | v1.7.12 | v1.7.12 |
| doxygen/doxygen | Release_1_18_0 | Release_1_19_0 | Release_1_19_0 |
| python/cpython | v3.15.2 | v3.15.3 | v3.15.3 |
| Kitware/CMake | v4.5.0 | v4.5.2 | v4.5.2 |
| ninja-build/ninja | v1.13.2 | v1.13.2 | v1.13.2 |
| llvm/llvm-project | llvmorg-23.1.8 | llvmorg-23.1.8 | llvmorg-23.1.8 |
| lycheeverse/lychee | lychee-v0.24.2 | lychee-v0.25.0 | lychee-v0.25.0 |
| koalaman/shellcheck | v0.11.0 | v0.12.0 | v0.12.0 |
| vcpkg-cmake | 2025-08-07 | 2026-12-15 | 2026-12-15 |
| vcpkg-cmake-config | 2026-07-21 | 2026-07-21 | 2026-07-21 |
| Conan Center CMake | recipe dependent | 4.5.1 | Registry trails upstream 4.5.2 |
| Ubuntu | 26.04 | 26.04 | 26.04 |
| macOS | 26 | 26 | 26 |
| Windows Server | 2025 | 2025 | 2025 |

The [runner images](https://github.com/actions/runner-images) supply the system compilers and utilities. The library keeps its C++20 consumer contract. CI uses the current CMake release. The 3.25 consumer minimum enables workflow presets and FetchContent SYSTEM. No standalone managed package references, Dockerfiles, submodules, Terraform, Helm, Poetry or pyproject manifests exist. The native NuGet restore fixture targets net11.0 with the exact global.json SDK.

[Action commits](research/actions.txt) resolve the stable tags. The actionlint Docker Hub tag 1.7.12 still resolves to sha256:b1934ee5f1c509618f2508e6eb47ee0d3520686341fec936f3b79331f9315667. Node and .NET use their distribution indexes. The vcpkg baseline tracks registry head because the latest monthly release predates it.
