"""Frozen datetime/UUID encoding cases; no HTTP capacity inference.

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
    origin = datetime(2026, 1, 2, 3, 4, 5, 123456)
    naive = [origin + timedelta(seconds=i, microseconds=i) for i in range(2000)]
    utc = [value.replace(tzinfo=timezone.utc) for value in naive]
    fixed = timezone(timedelta(hours=-5, minutes=-30))
    custom = CustomZone()
    # Diverse 128-bit values; no UUID generation or random source is timed.
    uuids = [UUID(int=((0x123456789abcdef0 + i) << 64) | (0xfedcba9876543210 - i))
             for i in range(2000)]
    page = [{'id': uuids[i], 'created': utc[i], 'updated': naive[i],
             'active': True, 'index': i, 'name': f'entity {i}'} for i in range(100)]
    return {
        'datetime_naive': (naive, {}),
        'datetime_utc': (utc, {}),
        'datetime_utc_seconds_z': (utc, {'omit_microseconds': True, 'utc_z': True}),
        'datetime_fixed_offset': ([v.replace(tzinfo=fixed) for v in naive], {}),
        'datetime_custom_offset': ([v.replace(tzinfo=custom) for v in naive], {}),
        'date': ([date(1, 1, 1) + timedelta(days=i * 1000) for i in range(2000)], {}),
        'uuid': (uuids, {}),
        'native_page': (page, {}),
        'small_native': ({'id': uuids[0], 'created': utc[0]}, {}),
        'native_keys': ({v: naive[i] for i, v in enumerate(uuids)}, {'non_str_keys': True}),
    }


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
