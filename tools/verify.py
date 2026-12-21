"""Run the local/CI suite without publishing or requiring service credentials.

Install requirements/dev.txt first. Fresh sdist installation may download the
backend versions in requirements/build.txt. Native sanitizers run separately;
see docs/verification.md.
"""
import argparse
from importlib import metadata
import os
from pathlib import Path
import shlex
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[1]


def run(*command, cwd=ROOT, env=None):
    command = [str(part) for part in command]
    print('+ ' + shlex.join(command), flush=True)
    subprocess.run(command, cwd=cwd, env=env, check=True)


def check_tools():
    if sys.implementation.name != 'cpython' or not (3, 11) <= sys.version_info[:2] <= (3, 15):
        raise RuntimeError('Verification requires GIL-enabled CPython 3.11–3.15')
    if sys.version_info >= (3, 13) and not sys._is_gil_enabled():
        raise RuntimeError('Free-threaded CPython is not a supported verification target')
    # Read the generated pins, including platform-specific dependencies. Do not
    # resolve new versions during verification or silently use an unpinned tool.
    from packaging.requirements import Requirement
    for line in (ROOT / 'requirements/dev.txt').read_text(encoding='utf-8').splitlines():
        if not line or line[0].isspace() or line.startswith('#'):
            continue
        requirement = Requirement(line.removesuffix('\\').strip())
        if requirement.marker is None or requirement.marker.evaluate():
            installed = metadata.version(requirement.name)
            if installed not in requirement.specifier:
                raise RuntimeError(f'{requirement.name} {installed} does not match {requirement}')


def verify(output, temporary):
    environment = os.environ.copy()
    # Older pip versions use PIP_CONSTRAINT for isolated build subprocesses.
    environment['PIP_CONSTRAINT'] = str(ROOT / 'requirements/build.txt')
    # pip rejects this setting with --no-build-isolation, even if inherited.
    # Only the fresh isolated distribution installs below need it.
    environment.pop('PIP_BUILD_CONSTRAINT', None)
    environment['PIP_DISABLE_PIP_VERSION_CHECK'] = '1'
    environment.pop('PYTHONPATH', None)
    python = sys.executable

    def command(*args):
        run(*args, env=environment)

    command(python, 'tools/update_readme.py', '--check')
    command(python, '-m', 'pip', 'check')
    command(python, '-m', 'pip', 'install', '--no-deps', '--no-build-isolation',
            '--no-index', '-e', ROOT)
    command(python, '-c',
            'from pathlib import Path; import cjson5; from cjson5 import _core; '
            'source = Path("src/cjson5").resolve(); '
            'print(cjson5.__file__); print(_core.__file__); '
            'assert Path(cjson5.__file__).resolve().parent == source; '
            'assert Path(_core.__file__).resolve().parent == source')
    command(python, '-m', 'unittest', 'discover', '-s', 'tests', '-v')
    command(python, 'benchmarks/suite.py', '--count', '10', '--repeat', '1',
            '--warmup', '0', '--output', temporary / 'benchmark-smoke.json')
    native = temporary / 'native'
    command('cmake', '-S', ROOT, '-B', native, '-DCMAKE_BUILD_TYPE=Debug',
            '-DCJSON5_BUILD_BENCHMARKS=ON')
    command('cmake', '--build', native, '--config', 'Debug')
    command('ctest', '--test-dir', native, '-C', 'Debug', '--output-on-failure')
    command(python, '-m', 'build', '--no-isolation', '--outdir', output)
    command(python, 'tools/check_archives.py', output)
    archives = sorted(output.glob('*.whl')) + sorted(output.glob('*.tar.gz'))
    command(python, '-m', 'twine', 'check', '--strict', *archives)
    distribution_environment = dict(environment)
    distribution_environment['PIP_BUILD_CONSTRAINT'] = str(ROOT / 'requirements/build.txt')
    run(python, 'tools/test_distributions.py', output, env=distribution_environment)
    command('git', 'diff', '--check')


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output-dir', type=Path,
                        help='Retain distributions in a new or empty directory')
    args = parser.parse_args(argv)
    if args.output_dir:
        output = args.output_dir.resolve()
        if output.exists() and (not output.is_dir() or any(output.iterdir())):
            parser.error('--output-dir must be a new or empty directory')
    try:
        check_tools()
        with tempfile.TemporaryDirectory(prefix='cjson5-verify-') as directory:
            temporary = Path(directory)
            output = args.output_dir.resolve() if args.output_dir else temporary / 'dist'
            output.mkdir(parents=True, exist_ok=True)
            verify(output, temporary)
    except (subprocess.CalledProcessError, OSError, RuntimeError, ImportError) as error:
        print(f'Verification failed: {error}', file=sys.stderr)
        print('Setup: python -m pip install --require-hashes -r requirements/dev.txt',
              file=sys.stderr)
        return 1
    print('Local verification passed. Review remote matrix and sanitizer checks separately.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
