"""Local synchronous JSON comparison; no timing thresholds or library changes.

Run with the checkout's venv Python, --repo CHECKOUT --output DIRECTORY.
MeteorJSON is a benchmark-only installation, not a cjson5 dependency.
"""
import argparse
import gc
import hashlib
import importlib
import importlib.metadata
import json
import math
import os
from pathlib import Path
import platform
import random
import resource
import statistics
import subprocess
import sys
import sysconfig
import time
from datetime import datetime, timezone

CASES = ('tiny', 'numbers', 'floats', 'arrays', 'objects', 'strings', 'records', 'long_string', 'deep',
         'json5_config', 'json5_records')
OPERATIONS = ('loads_str', 'loads_bytes', 'dumps_default', 'dumps_text', 'dumps_bytes')
LIBRARIES = ('cjson5', 'meteorjson', 'json', 'orjson', 'ujson', 'rapidjson', 'msgspec', 'pyjson5')
DISTRIBUTIONS = dict(cjson5='cjson5', meteorjson='meteorjson', json=None,
                     orjson='orjson', ujson='ujson', rapidjson='python-rapidjson',
                     msgspec='msgspec', pyjson5='pyjson5')
CORPUS_VERSION = 1


def workload(case, count):
    case = {'json5_config': 'tiny', 'json5_records': 'records'}.get(case, case)
    if case == 'tiny':
        return dict(port=8080, tags=['dev'], enabled=True)
    if case == 'numbers':
        return list(range(count))
    if case == 'floats':
        return [i * 0.125 - count / 16 for i in range(count)]
    if case == 'arrays':
        return [[i, True, None] for i in range(count)]
    if case == 'objects':
        return {'key' + str(i): i for i in range(count)}
    if case == 'strings':
        return ['π😀text\n' + str(i) for i in range(count)]
    if case == 'records':
        return [dict(id=i, name='item-' + str(i), active=i % 2 == 0,
                     score=i * 0.125, tags=['alpha', 'beta'],
                     metadata=dict(region='north', retries=i % 4))
                for i in range(max(1, count // 10))]
    if case == 'long_string':
        return {'text': 'abcπ😀\n\t"\\' * count}
    if case == 'deep':
        value = 0
        for _ in range(min(count, 100)):
            value = [value]
        return value
    raise ValueError(case)


def source_for(case, value):
    if case == 'json5_config':
        return "// configuration\n{port:+8080,tags:['dev',],enabled:true,}"
    if case == 'json5_records':
        return '/* JSON5 records */[\n' + ',\n'.join(
            "// row\n{id:+%d,name:'item-%d',active:%s,score:%s,tags:['alpha','beta',],"
            "metadata:{region:'north',retries:0x%x,},}" %
            (item['id'], item['id'], str(item['active']).lower(), repr(item['score']), item['metadata']['retries'])
            for item in value) + ',\n]'
    return json.dumps(value, ensure_ascii=False, separators=(',', ':'), allow_nan=False)


def operation_for(lib, name, value, source, binary):
    library = lib.__name__
    loads = lib.json.decode if library == 'msgspec' else getattr(lib, 'loads', None)
    dumps = lib.json.encode if library == 'msgspec' else getattr(lib, 'dumps', None)
    if library == 'pyjson5':
        if name == 'loads_str':
            return lambda: lib.decode(source, maxdepth=512)
        if name == 'loads_bytes':
            return lambda: lib.decode_utf8(binary, maxdepth=512)
        if name == 'dumps_bytes':
            return lambda: lib.encode_bytes(value)
        return lambda: lib.encode(value)
    if name == 'loads_str':
        return lambda: loads(source)
    if name == 'loads_bytes':
        return lambda: loads(binary)
    if name == 'dumps_default':
        return lambda: dumps(value)
    if library in ('cjson5', 'json', 'ujson', 'rapidjson'):
        options = dict(ensure_ascii=False, allow_nan=False)
        if library in ('cjson5', 'json'):
            options['separators'] = (',', ':')
        if library == 'ujson':
            options['escape_forward_slashes'] = False
        def compact():
            return dumps(value, **options)
        if name == 'dumps_text':
            return compact
        return lambda: compact().encode('utf-8')
    if name == 'dumps_text':
        return lambda: dumps(value).decode('utf-8')
    return lambda: dumps(value)


def peak_rss():
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * (1 if sys.platform == 'darwin' else 1024)


def validate(result, value, operation):
    if operation.startswith('loads'):
        assert result == value
    else:
        assert json.loads(result) == value


def child(args):
    lib = importlib.import_module(args.library)
    value = workload(args.case, args.count)
    source = source_for(args.case, value)
    binary = source.encode('utf-8')
    operation = operation_for(lib, args.operation, value, source, binary)
    gc.collect()
    baseline = peak_rss()
    if args.measure == 'memory':
        result = operation()
        peak = peak_rss()
        validate(result, value, args.operation)
        return dict(baseline_peak_rss_bytes=baseline, peak_rss_bytes=peak,
                    additional_peak_bytes=max(0, peak - baseline), source_bytes=len(binary))
    # A discarded warmup also calibrates the batch. GC stays enabled.
    start = time.perf_counter_ns()
    result = operation()
    warmup_ns = time.perf_counter_ns() - start
    validate(result, value, args.operation)
    del result
    calibration_calls = 20 if warmup_ns < 100000 else 0
    if calibration_calls:
        start = time.perf_counter_ns()
        for _ in range(calibration_calls):
            result = operation()
            del result
        warmup_ns = (time.perf_counter_ns() - start) / calibration_calls
    iterations = min(200000, max(1, math.ceil(args.target_ms * 1e6 / max(1, warmup_ns))))
    start = time.perf_counter_ns()
    for _ in range(iterations):
        result = operation()
        # Time result destruction consistently for both libraries.
        del result
    elapsed_ns = time.perf_counter_ns() - start
    # Untimed output validation and size accounting.
    result = operation()
    validate(result, value, args.operation)
    output_bytes = len(result.encode('utf-8') if isinstance(result, str) else result) if args.operation.startswith('dumps') else None
    return dict(seconds=elapsed_ns / 1e9 / iterations, iterations=iterations,
                calibration_calls=calibration_calls,
                batch_seconds=elapsed_ns / 1e9, warmup_seconds=warmup_ns / 1e9,
                source_chars=len(source), source_bytes=len(binary),
                source_sha256=hashlib.sha256(binary).hexdigest(),
                output_bytes=output_bytes,
                output_sha256=(hashlib.sha256(result.encode('utf-8') if isinstance(result, str) else result).hexdigest()
                               if args.operation.startswith('dumps') else None),
                result_type=type(result).__name__)


def command(*args, cwd=None):
    try:
        return subprocess.check_output(args, cwd=cwd, text=True, stderr=subprocess.DEVNULL).strip()
    except (OSError, subprocess.CalledProcessError):
        return None


def semantics():
    cases = {
        'comments': '{"x":/* comment */1}',
        'unquoted_keys': '{x:1}',
        'single_quotes': "{'x':'value'}",
        'trailing_comma': '{"x":1,}',
        'hex_integer': '{"x":0xff}',
        'leading_plus': '{"x":+1}',
        'infinity': '{"x":Infinity}',
        'large_integer_2pow80_plus1': '{"x":1208925819614629174706177}',
        'isolated_surrogate': '{"x":"\\ud800"}',
        'duplicate_keys': '{"x":1,"x":2}',
        'invalid_trailing_text': '{"x":1} garbage',
    }
    result = {}
    for name in LIBRARIES:
        lib = importlib.import_module(name)
        rows = result[name] = {}
        for label, source in cases.items():
            try:
                value = operation_for(lib, 'loads_str', None, source, source.encode('utf-8'))()
                rows[label] = dict(accepted=True, value_repr=repr(value),
                                   inner_type=type(value['x']).__name__)
            except Exception as error:
                rows[label] = dict(accepted=False, exception=type(error).__name__)
        for label, value in [('encode_large_integer', 2 ** 80), ('encode_nonfinite', float('inf'))]:
            try:
                rows[label] = dict(accepted=True, value_repr=repr(operation_for(lib, 'dumps_default', {'x': value}, '', b'')()))
            except Exception as error:
                rows[label] = dict(accepted=False, exception=type(error).__name__)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', type=Path, default=Path.cwd())
    parser.add_argument('--output', type=Path)
    parser.add_argument('--count', type=int, default=100000)
    parser.add_argument('--repeat', type=int, default=5)
    parser.add_argument('--target-ms', type=float, default=50)
    parser.add_argument('--case', choices=CASES)
    parser.add_argument('--child', action='store_true')
    parser.add_argument('--library', choices=LIBRARIES)
    parser.add_argument('--operation', choices=OPERATIONS)
    parser.add_argument('--measure', choices=('timing', 'memory'), default='timing')
    parser.add_argument('--libraries', choices=LIBRARIES, nargs='+', default=LIBRARIES)
    args = parser.parse_args()
    if args.count < 1 or args.repeat < 1 or args.target_ms <= 0:
        parser.error('count, repeat and target-ms must be positive')
    if args.child:
        print(json.dumps(child(args)))
        return
    if args.output is None:
        parser.error('--output is required')
    args.output.mkdir(parents=True, exist_ok=True)
    import cjson5
    import cjson5._core
    import meteorjson
    root = args.repo.resolve()
    assert Path(cjson5.__file__).resolve().parent == root / 'src/cjson5'
    report = dict(schema=1, corpus_version=CORPUS_VERSION,
                  started_utc=datetime.now(timezone.utc).isoformat(),
                  python=sys.version, platform=platform.platform(),
                  machine=platform.machine(), cpu=command('sysctl', '-n', 'machdep.cpu.brand_string'),
                  ram_bytes=command('sysctl', '-n', 'hw.memsize'),
                  compiler=command('c++', '--version'),
                  build_config={key: sysconfig.get_config_var(key) for key in ('CC', 'CXX', 'CFLAGS')},
                  build_environment={key: os.environ.get(key) for key in ('CC', 'CXX', 'CFLAGS', 'CXXFLAGS', 'LDFLAGS')},
                  git_commit=command('git', 'rev-parse', 'HEAD', cwd=root),
                  git_status=command('git', 'status', '--porcelain', cwd=root),
                  versions={name: importlib.metadata.version(DISTRIBUTIONS[name]) if DISTRIBUTIONS[name]
                            else platform.python_version() + ' (stdlib)' for name in args.libraries},
                  imports={name: importlib.import_module(name).__file__ for name in args.libraries},
                  cjson5_extension=cjson5._core.__file__,
                  extension_sha256=hashlib.sha256(Path(cjson5._core.__file__).read_bytes()).hexdigest(),
                  harness_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                  count=args.count, repeat=args.repeat, warmup_calls=1,
                  target_ms=args.target_ms, gc_enabled=True, seed=20261216,
                  semantics=semantics(), results=[])
    jobs = [(case, op, lib) for case in ((args.case,) if args.case else CASES)
            for op in OPERATIONS for lib in args.libraries
            if not case.startswith('json5_') or
            (lib in ('cjson5', 'pyjson5') and op.startswith('loads'))]
    samples = {job: [] for job in jobs}
    rng = random.Random(report['seed'])
    def run(job, measure):
        case, op, lib = job
        cmd = [sys.executable, str(Path(__file__).resolve()), '--child',
               '--case', case, '--operation', op, '--library', lib,
               '--count', str(args.count), '--target-ms', str(args.target_ms),
               '--measure', measure]
        return json.loads(subprocess.check_output(cmd, text=True, cwd=root))
    # Sequential fresh processes; shuffle each complete round to reduce order bias.
    for index in range(args.repeat):
        order = jobs[:]
        rng.shuffle(order)
        for job in order:
            samples[job].append(run(job, 'timing'))
        checkpoint = dict(report)
        checkpoint['results'] = [dict(case=case, operation=op, library=lib, samples=values,
                                      median_seconds=statistics.median(s['seconds'] for s in values))
                                 for (case, op, lib), values in samples.items()]
        (args.output / 'timings-partial.json').write_text(json.dumps(checkpoint, indent=2) + '\n')
        print(f'timing round {index + 1}/{args.repeat} complete', flush=True)
    # Independent single-call memory probes: no timing warmup, batching or validation
    # before reading high-water RSS; input/reference graph stays alive for both.
    for job in jobs:
        values = samples[job]
        memory = [run(job, 'memory') for _ in range(3)]
        seconds = [sample['seconds'] for sample in values]
        report['results'].append(dict(case=job[0], operation=job[1], library=job[2],
                                     samples=values, median_seconds=statistics.median(seconds),
                                     min_seconds=min(seconds), max_seconds=max(seconds),
                                     memory_samples=memory,
                                     median_peak_rss_bytes=statistics.median(m['peak_rss_bytes'] for m in memory),
                                     median_additional_peak_bytes=statistics.median(m['additional_peak_bytes'] for m in memory)))
        if job[2] == args.libraries[-1]:
            print(f'memory {job[0]} {job[1]} complete', flush=True)
    report['finished_utc'] = datetime.now(timezone.utc).isoformat()
    (args.output / 'results.json').write_text(json.dumps(report, indent=2) + '\n')
    print(args.output / 'results.json')


if __name__ == '__main__':
    main()
