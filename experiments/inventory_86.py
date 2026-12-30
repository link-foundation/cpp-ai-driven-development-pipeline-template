"""Compare issue 86's original locks with current registry versions."""
import concurrent.futures
import json
import re
import subprocess
import sys
from pathlib import Path


def git(path):
    return subprocess.check_output(['git', 'show', '99099a2:'+path], text=True)


def fetch(url):
    return json.loads(subprocess.check_output(['curl', '-fsSL', '--retry', '2',url]))


def query(pair):
    kind, name = pair
    try:
        if kind == 'python':
            return fetch('https://pypi.org/pypi/'+name+'/json')['info']['version']
        if kind == 'npm':
            return fetch('https://registry.npmjs.org/'+name+'/latest')['version']
        if name == 'node':
            return next(x['version'] for x in fetch('https://nodejs.org/dist/index.json') if '-' not in x['version'])
        if name == 'dotnet':
            return next(x['latest-sdk'] for x in fetch('https://builds.dotnet.microsoft.com/dotnet/release-metadata/releases-index.json')['releases-index'] if x['support-phase'] == 'active')
        if name == 'microsoft/vcpkg':
            return subprocess.check_output(['gh', 'api', 'repos/'+name+'/commits/master', '--jq', '.sha'], text=True).strip()
        if name in ('github/codeql-action', 'python/cpython', 'pre-commit/mirrors-clang-format'):
            return subprocess.check_output(['gh', 'api', 'repos/'+name+'/tags?per_page=100', '--paginate', '--jq', '.[].name'], text=True).splitlines()
        return subprocess.check_output(['gh', 'api', 'repos/'+name+'/releases/latest', '--jq', '.tag_name'], text=True).strip()
    except (subprocess.CalledProcessError, ValueError) as exc:
        print(exc, file=sys.stderr)
        return '?'


def collect():
    locks = {'python':{}, 'npm':{}, 'github':{}}
    for path in Path('scripts').glob('*.txt'):
        for name, v in re.findall(r'^([\w-]+)(?:\[.*?\])?==([^\s;]+)',git(str(path)),re.M):
            locks['python'].setdefault(name, set()).add(v)
    for path, info in json.loads(git('package-lock.json'))['packages'].items():
        if path:
            locks['npm'].setdefault(path.split('node_modules/')[-1],set()).add(info['version'])
    locks['npm']['npm']={'12.2.2'}
    for path in Path('.github/workflows').glob('*.yml'):
        for repo,v in re.findall(r'uses: ([\w.-]+/[\w.-]+).*?@\w+ # (\S+)',git(str(path))):
            locks['github'].setdefault(repo,set()).add(v)
    # Single-purpose pins outside the lockfiles at the prepared revision.
    locks['github'].update({
        'node': {'26.13.1'},
        'dotnet': {'11.0.101'},
        'microsoft/vcpkg': {'4702e381dbbd9b54d3f7e1eb565cd8981c1814cd'},
        'pre-commit/pre-commit-hooks': {'v6.0.0'},
        'pre-commit/mirrors-clang-format': {'v23.1.8'},
        'google/googletest': {'v1.18.0'},
        'google/benchmark': {'v1.10.0'},
        'cpm-cmake/CPM.cmake': {'v0.43.2'},
        'microsoft/vcpkg-tool': {'2026-10-29'},
        'rhysd/actionlint': {'v1.7.12'},
        'doxygen/doxygen': {'Release_1_18_0'},
        'python/cpython': {'v3.15.2'},
        'Kitware/CMake': {'v4.5.0'},
        'ninja-build/ninja': {'v1.13.2'},
        'llvm/llvm-project': {'llvmorg-23.1.8'},
        'lycheeverse/lychee': {'lychee-v0.24.2'},
        'koalaman/shellcheck': {'v0.11.0'},
    })
    return locks


if __name__ == '__main__':
    with concurrent.futures.ThreadPoolExecutor(5) as pool:
        for kind, lock in collect().items():
            for name, v in zip(lock,pool.map(query,[(kind,n) for n in lock])):
                if isinstance(v,list):
                    v=max((x for x in v if re.fullmatch(r'v\d+\.\d+\.\d+',x)),key=lambda x:tuple(map(int,x[1:].split('.'))))
                print(kind, name,', '.join(sorted(lock[name])),v,flush=True)
