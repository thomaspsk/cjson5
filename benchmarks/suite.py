"""Versioned end-to-end workloads; JSON reports, no timing pass thresholds.

python benchmarks/suite.py --count 100000 --repeat 5 --output /tmp/baseline.json
python benchmarks/suite.py --compare /tmp/baseline.json /tmp/candidate.json
Use --profile /tmp/encode.prof --case numbers --operation dumps for cProfile.
"""
import argparse
import cProfile
import hashlib
import json
import os
from pathlib import Path
import platform
import statistics
import subprocess
import sys
import sysconfig
import time

import cjson5
from cjson5 import _core

CORPUS_VERSION = 1
CASES = ('tiny', 'arrays', 'objects', 'numbers', 'strings', 'comments', 'deep', 'invalid')
LIMIT_PROFILE = dict(max_size=65536, max_depth=32, max_int_digits=128, allow_duplicate_keys=False)


def workload(case, count):
    """Return source, expected value, decode options. No external corpus."""
    options = {}
    if case == 'bounded':
        value = [0] * min(count, 32767)
        return '[' + ','.join('0' for _ in value) + ']', value, LIMIT_PROFILE
    if case == 'tiny':
        return "{port:+8080,tags:['dev',],enabled:true}", dict(port=8080, tags=['dev'], enabled=True), options
    if case == 'arrays':
        value = [[i, True, None] for i in range(count)]
    elif case == 'objects':
        value = {'key' + str(i): i for i in range(count)}
    elif case == 'numbers':
        value = list(range(count))
    elif case == 'strings':
        value = ['π😀text\n' + str(i) for i in range(count)]
    elif case == 'comments':
        return '/*' + 'x' * (count * 64) + '*/0', 0, options
    elif case == 'deep':
        depth = min(count, 512)
        value = 0
        for _ in range(depth):
            value = [value]
        return '[' * depth + '0' + ']' * depth, value, options
    elif case == 'invalid':
        return '/*' + 'x' * (count * 64), None, options
    else:
        raise ValueError(case)
    return json.dumps(value, ensure_ascii=False), value, options


def peak_rss():
    try:
        import resource
    except ImportError:
        # Unavailable on Windows; never substitute a different memory metric.
        return None
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * (1 if sys.platform == 'darwin' else 1024)


def graph_bytes(root):
    """Shallow-size sum for unique supported objects; excludes allocator overhead."""
    seen, pending, total = set(), [root], 0
    while pending:
        value = pending.pop()
        if id(value) in seen:
            continue
        seen.add(id(value))
        total += sys.getsizeof(value)
        if isinstance(value, dict):
            pending.extend(value.keys())
            pending.extend(value.values())
        elif isinstance(value, (list, tuple)):
            pending.extend(value)
    return total


def child(args):
    baseline = peak_rss()
    source, value, options = workload(args.case, args.count)
    def operation():
        if args.operation == 'loads':
            if args.case == 'invalid':
                try:
                    cjson5.loads(source, **options)
                except cjson5.JSON5DecodeError:
                    return None
                raise AssertionError('invalid workload accepted')
            return cjson5.loads(source, **options)
        if args.case == 'bounded':
            return cjson5.dumps(value, separators=(',', ':'), **options)
        return cjson5.dumps(value)
    iterations = 1000 if args.case == 'tiny' else 1
    for _ in range(args.warmup):
        operation()
    profiler = cProfile.Profile() if args.profile else None
    if profiler:
        profiler.enable()
    start = time.perf_counter()
    for _ in range(iterations):
        result = operation()
    seconds = (time.perf_counter() - start) / iterations
    if profiler:
        profiler.disable()
        profiler.dump_stats(args.profile)
    peak = peak_rss()
    # Validation and size traversal are deliberately outside time/RSS capture.
    if args.operation == 'dumps':
        decoded = cjson5.loads(result)
        if args.case == 'deep':
            assert result == source
        else:
            assert decoded == value
    elif args.case == 'deep':
        assert cjson5.dumps(result) == source
    elif args.case not in ('invalid', 'deep'):
        assert result == value
    chars = len(source) if args.operation == 'loads' else len(result)
    return dict(case=args.case, operation=args.operation, source_sha256=hashlib.sha256(
        source.encode('utf-8')).hexdigest(), source_chars=len(source), chars=chars,
        iterations=iterations, seconds=seconds, chars_per_second=chars / seconds,
        source_object_bytes=sys.getsizeof(source), python_graph_bytes=graph_bytes(value),
        baseline_rss_bytes=baseline, peak_rss_bytes=peak,
        peak_growth_per_char=(peak - baseline) / chars if peak is not None else None)


def metadata(args):
    def command(*command):
        try:
            return subprocess.check_output(command, text=True, stderr=subprocess.DEVNULL).strip()
        except (OSError, subprocess.CalledProcessError):
            return None
    return dict(schema=1, corpus_version=CORPUS_VERSION, python=sys.version,
                python_compiler=platform.python_compiler(), platform=platform.platform(),
                machine=platform.machine(), processor=platform.processor(),
                cpu=command('sysctl', '-n', 'machdep.cpu.brand_string') if sys.platform == 'darwin' else platform.processor(),
                native_compiler=command(os.environ.get('CXX', 'c++'), '--version'),
                build_config={key: sysconfig.get_config_var(key) for key in ('CC', 'CXX', 'CFLAGS', 'CONFIG_ARGS')},
                build_environment={key: os.environ.get(key) for key in ('CC', 'CXX', 'CFLAGS', 'CXXFLAGS', 'LDFLAGS')},
                git_commit=command('git', 'rev-parse', 'HEAD'), git_status=command('git', 'status', '--porcelain'),
                facade=cjson5.__file__, extension=_core.__file__, count=args.count,
                warmup=args.warmup, repeat=args.repeat)


def compare(paths):
    before, after = [json.loads(Path(path).read_text()) for path in paths]
    for key in ('schema', 'corpus_version', 'count', 'warmup', 'repeat', 'python', 'machine', 'platform', 'native_compiler', 'build_config', 'build_environment'):
        if before[key] != after[key]:
            raise ValueError(f'incompatible comparison: {key}')
    old = {(row['case'], row['operation']): row for row in before['results']}
    new = {(row['case'], row['operation']): row for row in after['results']}
    if old.keys() != new.keys():
        raise ValueError('incompatible workload selection')
    for key, row in new.items():
        previous = old[key]
        assert previous['samples'][0]['source_sha256'] == row['samples'][0]['source_sha256']
        print(json.dumps(dict(case=key[0], operation=key[1], before_seconds=previous['median_seconds'],
                              after_seconds=row['median_seconds'], after_over_before=row['median_seconds'] / previous['median_seconds'])))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--count', type=int, default=100000)
    parser.add_argument('--repeat', type=int, default=5)
    parser.add_argument('--warmup', type=int, default=1)
    parser.add_argument('--case', choices=CASES + ('bounded',))
    parser.add_argument('--operation', choices=('loads', 'dumps'))
    parser.add_argument('--output', type=Path)
    parser.add_argument('--profile', type=Path)
    parser.add_argument('--compare', nargs=2)
    parser.add_argument('--child', action='store_true', help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.compare:
        compare(args.compare)
        return
    if args.count < 1 or args.repeat < 1 or args.warmup < 0:
        parser.error('count/repeat must be positive; warmup must be nonnegative')
    if args.case == 'invalid' and args.operation == 'dumps':
        parser.error('the invalid workload measures decoding only')
    if args.child:
        print(json.dumps(child(args)))
        return
    if args.profile and (not args.case or not args.operation or args.repeat != 1):
        parser.error('profiling requires --case, --operation and --repeat 1')
    report = metadata(args)
    report['results'] = []
    for case in (args.case,) if args.case else CASES:
        for operation in (args.operation,) if args.operation else ('loads', 'dumps'):
            if case == 'invalid' and operation == 'dumps':
                continue
            command = [sys.executable, str(Path(__file__).resolve()), '--child', '--case', case,
                       '--operation', operation, '--count', str(args.count), '--warmup', str(args.warmup)]
            if args.profile:
                command.extend(('--profile', str(args.profile)))
            samples = [json.loads(subprocess.check_output(command, text=True)) for _ in range(args.repeat)]
            report['results'].append(dict(case=case, operation=operation, samples=samples,
                median_seconds=statistics.median(row['seconds'] for row in samples)))
    output = json.dumps(report, indent=2) + '\n'
    if args.output:
        args.output.write_text(output)
    else:
        print(output, end='')


if __name__ == '__main__':
    main()
