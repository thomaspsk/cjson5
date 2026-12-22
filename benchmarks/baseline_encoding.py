"""Frozen baseline encoder and mixed-graph cases; no HTTP capacity inference.

Five alternating samples use calibrated batches. The oracle uses datetime's
ISO formatting and UUID spelling before timing. --profile CASE --seconds N
runs only cjson5 for a native sampler, independently of benchmark timings.
"""
import argparse
from datetime import date, datetime, timedelta, timezone, tzinfo
import hashlib
from importlib.metadata import version
import json
import os
from pathlib import Path
import platform
import statistics
import subprocess
import sys
import time
from uuid import UUID


class CustomZone(tzinfo):
    def utcoffset(self, value):
        return timedelta(hours=5, minutes=30, seconds=12, microseconds=345678)


def workloads():
    stamp = datetime(2026, 1, 2, 3, 4, 5, tzinfo=timezone.utc)
    uid = UUID(int=123)
    row = dict(id=str(uid), created=stamp.isoformat(), updated=stamp.isoformat(),
               date='2026-01-02', name='public synthetic entity', active=True,
               score=12.5, description='x' * 650, tags=['one', 'two'])
    result = {}
    for count in (100, 1000):
        plain = [dict(row, index=i) for i in range(count)]
        first = [dict(item) for item in plain]
        first[0]['id'] = uid
        last = [dict(item) for item in plain]
        last[-1]['id'] = uid
        native = [dict(item, id=uid, created=stamp, updated=stamp,
                       date=stamp.date()) for item in plain]
        for name, graph in [('plain', plain), ('first_uuid', first), ('last_uuid', last),
                            ('wrapper_plain', {'rows': plain, 'stamp': stamp.isoformat()}),
                            ('wrapper_datetime', {'rows': plain, 'stamp': stamp}),
                            ('all_native', native)]:
            result[f'{count}/{name}'] = (graph, {'non_str_keys': True})
    for count in (100, 1000):
        result[f'{count}/unicode'] = ([dict(item, name='café déjà vu') for item in result[f'{count}/plain'][0]], {})
        result[f'{count}/escaped'] = ([dict(item, description='quote \" slash \\ newline\n' * 30) for item in result[f'{count}/plain'][0]], {})
    for count in (100, 1000):
        result[f'{count}/unicode_ascii'] = ([dict(item, name='cafe deja vu') for item in result[f'{count}/plain'][0]], {})
    result['small_plain'] = ({'ok': True, 'id': 123}, {})
    result['short_escaped'] = (['quote"', 'slash\\', 'line\n', 'tab\t'] * 500, {})
    result['unique_records'] = ([{'key': f'value {i}', 'number': i} for i in range(2000)], {})
    result['log_native'] = ({'time': stamp, 'level': 'INFO', 'message': 'request complete'}, {'utc_z': True})
    result['log_strings'] = ({'time': '2026-01-02T03:04:05Z', 'level': 'INFO', 'message': 'request complete'}, {})
    return result


def oracle(obj, omit_microseconds=False, utc_z=False):
    if type(obj) is datetime:
        text = obj.isoformat(timespec='seconds' if omit_microseconds else 'auto')
        return text[:-6] + 'Z' if utc_z and text.endswith('+00:00') else text
    if type(obj) is date:
        return obj.isoformat()
    if type(obj) is UUID:
        return str(obj)
    if isinstance(obj, dict):
        return {oracle(key, omit_microseconds, utc_z): oracle(value, omit_microseconds, utc_z)
                for key, value in obj.items()}
    if isinstance(obj, list):
        return [oracle(value, omit_microseconds, utc_z) for value in obj]
    return obj


def main():
    import cjson5
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--label', required=True)
    parser.add_argument('--output', type=Path)
    parser.add_argument('--build-log', type=Path)
    parser.add_argument('--profile', choices=tuple(workloads()))
    parser.add_argument('--seconds', type=float, default=20)
    parser.add_argument('--meteorjson', action='store_true', help='Include installed pinned reference')
    args = parser.parse_args()
    data = workloads()
    common = dict(ensure_ascii=False, allow_nan=False, separators=(',', ':'))
    if args.profile:
        value, options = data[args.profile]
        print(f'pid={os.getpid()}', flush=True)
        end = time.monotonic() + args.seconds
        while time.monotonic() < end:
            cjson5.dumps(value, native_types=True, **common, **options)
        return
    if not args.output:
        parser.error('--output is required without --profile')
    versions = {'cjson5': version('cjson5')}
    if args.meteorjson:
        import meteorjson
        versions['meteorjson'] = version('meteorjson')
    cases, fingerprints, reference_compatibility = {}, {}, {}
    for name, (value, extra) in data.items():
        plain = oracle(value, extra.get('omit_microseconds', False), extra.get('utc_z', False))
        expected = json.dumps(plain, **common)
        fingerprints[name] = dict(chars=len(expected), bytes=len(expected.encode()),
                                  sha256=hashlib.sha256(expected.encode()).hexdigest())
        for mode, encode in [('str', cjson5.dumps), ('bytes', cjson5.dumps_bytes)]:
            for kind, graph, options in [('native', value, dict(native_types=True, **extra)),
                                         ('strings', plain, {})]:
                call = lambda encode=encode, graph=graph, options=options: encode(graph, **common, **options)
                assert call() == (expected if mode == 'str' else expected.encode())
                cases[f'{name}/{mode}/{kind}'] = call
        if args.meteorjson:
            flags = (meteorjson.OPT_OMIT_MICROSECONDS if extra.get('omit_microseconds') else 0)
            flags |= meteorjson.OPT_UTC_Z if extra.get('utc_z') else 0
            flags |= meteorjson.OPT_NON_STR_KEYS if extra.get('non_str_keys') else 0
            call = lambda value=value, flags=flags: meteorjson.dumps(value, option=flags)
            try:
                compatible = call() == expected.encode()
                reference_compatibility[name] = 'matches' if compatible else 'different output; not timed'
            except Exception as error:
                compatible = False
                reference_compatibility[name] = f'{type(error).__name__}; not timed'
            if compatible:
                cases[f'{name}/bytes/meteorjson'] = call
    loops, samples = {}, {name: [] for name in cases}
    for name, call in cases.items():
        count = 1
        while True:
            start = time.perf_counter()
            for _ in range(count):
                call()
            elapsed = time.perf_counter() - start
            if elapsed >= 0.01:
                break
            count *= 2
        loops[name] = max(1, int(count * 0.05 / elapsed))
    for round in range(5):
        for name in list(cases)[::1 if round % 2 == 0 else -1]:
            start = time.perf_counter_ns()
            for _ in range(loops[name]):
                cases[name]()
            samples[name].append((time.perf_counter_ns() - start) / loops[name] / 1000)
    root = Path(__file__).resolve().parents[1]
    assert Path(cjson5.__file__).resolve().is_relative_to(root.resolve()), cjson5.__file__
    assert Path(cjson5._core.__file__).resolve().is_relative_to(root.resolve()), cjson5._core.__file__
    result = dict(label=args.label, versions=versions, python=sys.version,
                  platform=platform.platform(), metadata_redacted=True,
                  git_commit=subprocess.check_output(['git', 'rev-parse', 'HEAD'], text=True).strip(),
                  git_dirty=bool(subprocess.check_output(['git', 'status', '--porcelain'], text=True)),
                  facade='src/cjson5/__init__.py', extension=Path(cjson5._core.__file__).name,
                  extension_sha256=hashlib.sha256(Path(cjson5._core.__file__).read_bytes()).hexdigest(),
                  build_log_sha256=hashlib.sha256(args.build_log.read_bytes()).hexdigest() if args.build_log else None,
                  harness_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                  source_hashes={str(path.relative_to(root)): hashlib.sha256(path.read_bytes()).hexdigest()
                                 for path in sorted((root / 'src').rglob('*'))
                                 if path.suffix in ('.py', '.pyi', '.cpp', '.hpp')},
                  fingerprints=fingerprints, reference_compatibility=reference_compatibility,
                  loops=loops, samples_us=samples,
                  median_us={name: statistics.median(rows) for name, rows in samples.items()})
    args.output.write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result['median_us'], indent=2))


if __name__ == '__main__':
    main()
