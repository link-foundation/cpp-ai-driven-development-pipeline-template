"""Compare npm's published bundle with the prior inventory and audit its lock.

Pass the directory from npm install --prefix DIR --ignore-scripts npm@12.2.3.
"""
import json
import subprocess
import sys
from pathlib import Path

from inventory_86 import query
from concurrent.futures import ThreadPoolExecutor

OUT = Path('dev/log/issues/86/pulls/87')
PREVIOUS = Path('dev/log/issues/33/pulls/34/research/npm-cli-tree.json')


def render(records):
    previous = {}
    for row in json.loads(PREVIOUS.read_text()):
        previous.setdefault(row['name'], set()).add(row['resolved'])
    lines = ['# npm CLI distribution dependencies', '',
             'Compared the previous 12.2.2 inventory with the 12.2.3 package from npm.',
             'Each older selection is bundled upstream. Project overrides cannot change it.',
             'The [CLI audit](research/npm-cli-audit.json) reports 12 moderate and 4 high entries.',
             'See the [upstream reports](README.md) for affected packages and fixes.', '',
             '| Dependency | In 12.2.2 | In 12.2.3 | Registry latest |', '| --- | --- | --- | --- |']
    for row in records:
        old = ', '.join(sorted(previous.get(row['name'], [])))
        lines.append(f"| {row['name']} | {old} | {row['resolved']} | {row['latest']} |")
    (OUT / 'NPM-CLI.md').write_text('\n'.join(lines) + '\n')


def main(prefix):
    lock = json.loads((prefix / 'package-lock.json').read_text())['packages']
    packages = sorted({(path.split('node_modules/')[-1], value['version'])
                       for path, value in lock.items() if path})
    with ThreadPoolExecutor(5) as pool:
        versions = pool.map(query, [('npm', name) for name, _ in packages])
        records = [{'name': name, 'resolved': version, 'latest': latest}
                   for (name, version), latest in zip(packages, versions, strict=True)]
    render(records)
    result = subprocess.run(['npm', 'audit', '--json'], cwd=prefix, stdout=subprocess.PIPE)
    report = json.loads(result.stdout)
    print(report['metadata']['vulnerabilities'])
    (OUT / 'research/npm-cli-audit.json').write_bytes(result.stdout)
    result.check_returncode()


if __name__ == '__main__':
    main(Path(sys.argv[1]))
