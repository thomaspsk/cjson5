"""Check the installed artifact and run semantics outside the source checkout.

Used by cibuildwheel and fresh-install checks. Only stdlib is required.
"""
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
import tempfile
import tomllib


def main():
    root = Path(__file__).resolve().parents[1]
    project = tomllib.loads((root / 'pyproject.toml').read_text(encoding='utf-8'))['project']
    check = runpy.run_path(str(root / 'tools/check_installed.py'))['main']
    check(project['version'])
    with tempfile.TemporaryDirectory(prefix='cjson5-installed-') as temporary:
        tests = Path(temporary) / 'tests'
        shutil.copytree(root / 'tests', tests, ignore=shutil.ignore_patterns('__pycache__'))
        # Bootstrap checks checkout locations; release tooling checks the source
        # tree. Neither belongs in a wheel's runtime semantic suite.
        for pattern in ('test_cjson5.py', 'test_decoder.py', 'test_encoder.py',
                        'test_streams.py', 'test_async.py', 'test_service_options.py', 'test_service_gaps.py', 'test_unicode_calls.py', 'test_unicode_encoding.py', 'test_decoding_performance.py', 'test_decoding_correctness.py'):
            subprocess.run([sys.executable, '-I', '-m', 'unittest', 'discover',
                            '-s', str(tests), '-p', pattern, '-v'],
                           cwd=temporary, check=True)


if __name__ == '__main__':
    main()
