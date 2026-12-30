"""A fresh install must use the committed versions on every supported platform."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def pins(text):
    return dict(re.findall(r'^([\w-]+)==([^\s;]+)', text, re.M))


def test_generated_manifests_use_the_shared_resolution():
    scripts = ROOT / 'scripts'
    locked = pins((scripts / 'constraints.txt').read_text())
    assert locked
    for group in ('ci', 'security', 'toolchain'):
        source = pins((scripts / f'requirements-{group}.in').read_text())
        manifest = (scripts / f'requirements-{group}.txt').read_text()
        assert '-c constraints.txt' in manifest
        assert pins(manifest) == source
        assert all(locked.get(name) == version for name, version in source.items())


def test_hook_formatter_matches_ci():
    ci = pins((ROOT / 'scripts/requirements-ci.txt').read_text())
    hooks = (ROOT / '.pre-commit-config.yaml').read_text()
    formatter = hooks.split('repo: https://github.com/pre-commit/mirrors-clang-format', 1)[1]
    assert re.search(r'rev: [a-f0-9]{40}  # frozen: v' + re.escape(ci['clang-format']) + r'\b', formatter)


def test_every_python_job_uses_the_declared_stable_version():
    version = (ROOT / '.python-version').read_text().strip()
    for workflow in (ROOT / '.github/workflows').glob('*.yml'):
        for pin in re.findall(r"python-version: '([^']+)'", workflow.read_text()):
            assert pin == version, workflow.name


def test_codeql_steps_share_one_revision():
    workflow = (ROOT / '.github/workflows/security.yml').read_text()
    steps = re.findall(r'uses: github/codeql-action/([\w-]+)@(\S+)', workflow)
    assert {'init', 'analyze'} <= {step for step, _ in steps}
    assert len({revision for _, revision in steps}) == 1


def test_dependabot_coverage_and_cooldown():
    import yaml

    updates = yaml.safe_load((ROOT / '.github/dependabot.yml').read_text())['updates']
    expected = {('pip', '/scripts')}
    expected.update((name, '/') for name in (
        'github-actions', 'npm', 'pre-commit', 'vcpkg', 'dotnet-sdk', 'nuget',
    ))
    assert expected <= {(entry['package-ecosystem'], entry['directory']) for entry in updates}
    for entry in updates:
        assert entry['schedule']['interval'] == 'weekly'
        assert entry['cooldown']['default-days'] >= 7


def test_scanner_toolchain_matches_ci():
    import json

    project = json.loads((ROOT / 'package.json').read_text())
    node = (ROOT / '.node-version').read_text().strip()
    npm = project['packageManager'].removeprefix('npm@')
    assert project['engines'] == {'node': f'>={node}', 'npm': f'>={npm}'}
    workflow = (ROOT / '.github/workflows/release.yml').read_text()
    assert f'install --global npm@{npm}' in workflow


def test_cmake_action_uses_consistent_cmake_and_ninja_pins():
    """All build paths use the current toolkit action, without warning suppression."""
    import yaml

    ninja = pins((ROOT / 'scripts/requirements-toolchain.txt').read_text())['ninja']
    found = 0
    for workflow in (ROOT / '.github/workflows').glob('*.yml'):
        text = workflow.read_text()
        assert 'jwlawson/actions-setup-cmake@' not in text
        assert 'NODE_NO_WARNINGS' not in text
        assert '--no-deprecation' not in text
        data = yaml.safe_load(text)
        for job in data.get('jobs', {}).values():
            for step in job.get('steps', []):
                if step.get('uses', '').startswith('lukka/get-cmake@'):
                    assert step['with']['cmakeVersion'] == '4.5.2'
                    assert step['with']['ninjaVersion'] == ninja
                    found += 1
    assert found == 10
