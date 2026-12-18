"""Assert source/typing/docs/license coverage without installing artifacts."""
from pathlib import Path
import sys
import tarfile
import zipfile


def main(directory):
    directory = Path(directory)
    sources = list(directory.glob('*.tar.gz'))
    wheels = list(directory.glob('*.whl'))
    assert len(sources) == len(wheels) == 1, (sources, wheels)
    with tarfile.open(sources[0]) as archive:
        names = {name.split('/', 1)[1] for name in archive.getnames() if '/' in name}
    for path in ('LICENSE', 'README.md', 'CHANGELOG.md', 'CONTRIBUTING.md', 'SECURITY.md',
                 'pyproject.toml', '.python-version', 'setup.py', 'docs/api.md', 'docs/releasing.md',
                 'docs/development.md', 'docs/history.md', 'docs/performance.md', 'docs/UNICODE-LICENSE.txt',
                 'benchmarks/suite.py', 'benchmarks/storage.cpp', 'benchmarks/asyncio_phases.py',
                 'benchmarks/__init__.py', 'benchmarks/libraries.py', 'docs/benchmarking.md',
                 'requirements/benchmarks.txt', 'tests/test_benchmarks.py',
                 'benchmarks/results/library-baseline-2026-12-16/results.json',
                 'benchmarks/results/library-baseline-2026-12-16/profiles.json',
                 'benchmarks/results/library-baseline-2026-12-16/build.txt',
                 'benchmarks/results/library-baseline-2026-12-16/harness.py',
                 'benchmarks/results/m4-before.json', 'benchmarks/results/m4-after.json',
                 'src/native/parser.cpp', 'src/native/parser.hpp', 'src/native/encoder.cpp',
                 'src/native/encoder.hpp', 'src/native/async.cpp', 'src/native/python.cpp', 'src/native/unicode.hpp',
                 'src/cjson5/__init__.pyi', 'src/cjson5/py.typed',
                 'tools/check_release.py', 'tools/test_installed.py', 'tools/verify.py',
                 'docs/verification.md', 'docs/workflow.md',
                 'requirements/dev.txt', 'requirements/dev.in', 'requirements/build.txt',
                 '.github/pull_request_template.md',
                 '.github/dependabot.yml', '.github/workflows/maintenance.yml',
                 '.github/workflows/ci.yml', '.github/workflows/verification.yml',
                 '.github/workflows/distributions.yml', '.github/workflows/wheels.yml',
                 '.github/ISSUE_TEMPLATE/bug_report.yml',
                 '.github/ISSUE_TEMPLATE/feature_request.yml',
                 '.github/ISSUE_TEMPLATE/config.yml',
                 '.agents/skills/how-to-verify/SKILL.md'):
        assert path in names, path
    with zipfile.ZipFile(wheels[0]) as archive:
        names = archive.namelist()
    for path in ('cjson5/__init__.py', 'cjson5/_encoder.py', 'cjson5/_async.py', 'cjson5/__init__.pyi', 'cjson5/py.typed'):
        assert path in names, path
    for license in ('LICENSE', 'UNICODE-LICENSE.txt'):
        assert any(name.endswith('/' + license) for name in names), license
    assert any(name.startswith('cjson5/_core') and name.endswith(('.so', '.pyd')) for name in names)
    print('Distribution contents checked:', sources[0].name, wheels[0].name)


if __name__ == '__main__':
    main(sys.argv[1])
