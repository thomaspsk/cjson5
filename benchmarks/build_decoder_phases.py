"""Build the standalone phase diagnostic with this Python's embedding library.

Use a Unix-style C++14 compiler; measured here on macOS/CPython 3.15. This is
not part of the package build. Build separately from timing/profiling commands.
"""
import argparse
from pathlib import Path
import shlex
import subprocess
import sysconfig


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--ascii-construction', action='store_true',
                        help='Use the 0.1.9 proven-ASCII constructor in conversion timing')
    parser.add_argument('--strings', action='store_true',
                        help='Build the 0.1.11 string-content phase diagnostic')
    args = parser.parse_args()
    root = args.repo.resolve()
    command = shlex.split(sysconfig.get_config_var('CXX'))
    if args.ascii_construction:
        command += ['-DCJSON5_ASCII_CONSTRUCTION=1']
    if args.strings and 'bool ascii_escapes' in (root / 'src/native/parser.hpp').read_text():
        command += ['-DCJSON5_ASCII_ESCAPES=1']
    command += ['-std=c++14', '-O3', '-g', '-fno-omit-frame-pointer', '-Wall', '-Wextra',
                '-Wno-unused-variable', '-I' + sysconfig.get_path('include'),
                '-I' + str(root / 'src/native'),
                str(Path(__file__).with_name('decoder_string_phases.cpp') if args.strings
                    else root / 'benchmarks/decoder_phases.cpp')]
    command += [str(root / 'src/native' / name) for name in ('parser.cpp', 'encoder.cpp', 'async.cpp')]
    command += ['-L' + sysconfig.get_config_var('LIBDIR'),
                '-Wl,-rpath,' + sysconfig.get_config_var('LIBDIR'),
                '-lpython' + sysconfig.get_config_var('LDVERSION')]
    command += shlex.split(sysconfig.get_config_var('LIBS') or '')
    command += shlex.split(sysconfig.get_config_var('SYSLIBS') or '')
    command += ['-o', str(args.output.resolve())]
    print(shlex.join(command), flush=True)
    subprocess.run(command, check=True)


if __name__ == '__main__':
    main()
