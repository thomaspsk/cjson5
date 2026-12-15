"""Fresh wheel/sdist installs and semantic suites, without checkout import paths.

Build isolation for an sdist may fetch declared build dependencies. Run from the
repository root after `python -m build`; does not publish any packages.
"""
from pathlib import Path
import subprocess
import sys
import tempfile
import venv


def run(*args, cwd):
    subprocess.run([str(arg) for arg in args], cwd=cwd, check=True)


def main(directory):
    root = Path(__file__).resolve().parents[1]
    artifacts = list(Path(directory).resolve().glob('*.whl')) + list(Path(directory).resolve().glob('*.tar.gz'))
    assert len(artifacts) == 2, artifacts
    with tempfile.TemporaryDirectory(prefix='cjson5-distributions-') as temporary:
        temporary = Path(temporary)
        for i, artifact in enumerate(artifacts):
            env = temporary / f'env-{i}'
            venv.EnvBuilder(with_pip=True).create(env)
            python = env / ('Scripts/python.exe' if sys.platform == 'win32' else 'bin/python')
            run(python, '-m', 'pip', 'install', '--no-deps', artifact, cwd=temporary)
            run(python, '-I', root / 'tools/test_installed.py', cwd=temporary)


if __name__ == '__main__':
    main(sys.argv[1])
