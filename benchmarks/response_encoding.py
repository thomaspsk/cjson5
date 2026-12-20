"""Synthetic response encoding; no inference about HTTP capacity.

Run the same harness on each build with --label NAME --output PATH. Five
alternating samples use calibrated batches; output is checked before timing.
--profile SECONDS runs only the plain 1,000-entity response for a native sampler.
"""
import argparse
from datetime import datetime, timezone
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


def payloads():
    entity = dict(id=str(UUID(int=123)), created='2026-01-02T03:04:05+00:00',
                  name='public synthetic entity', active=True, score=12.5,
                  description='x' * 650, tags=['one', 'two'])
    # Independent objects match normal decoded application response graphs.
    page = [dict(entity, index=i) for i in range(100)]
    large = [dict(entity, index=i) for i in range(1000)]
    native = [dict(row, id=UUID(int=i), created=datetime(2026, 1, 2, 3, 4, 5,
                   tzinfo=timezone.utc)) for i, row in enumerate(page)]
    return {'small': {'ok': True, 'id': 123}, 'page': page, 'large': large,
            'native_page': native,
            'escaped_page': [dict(row, description=('quote " slash \\ newline\n' * 30))
                             for row in page],
            'unicode_page': [dict(row, description=('π😀é' * 200)) for row in page]}


def main():
    import cjson5
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--label', required=True)
    parser.add_argument('--output')
    parser.add_argument('--profile', type=float, default=0)
    args = parser.parse_args()
    data = payloads()
    options = dict(ensure_ascii=False, allow_nan=False, separators=(',', ':'))
    if args.profile:
        print(f'pid={os.getpid()}', flush=True)
        end = time.monotonic() + args.profile
        while time.monotonic() < end:
            cjson5.dumps(data['large'], **options)
        return
    if not args.output:
        parser.error('--output is required without --profile')
    cases, fingerprints = {}, {}
    for name, value in data.items():
        flags = ({'native_types': True} if name == 'native_page' else {})
        expected = json.dumps(value, default=lambda obj: obj.isoformat()
                              if isinstance(obj, datetime) else str(obj), **options)
        variants = [('base', flags)]
        if name in ('small', 'page', 'large'):
            variants += [('native_types', {'native_types': True}),
                         ('non_str_keys', {'non_str_keys': True}),
                         ('both', {'native_types': True, 'non_str_keys': True})]
        fingerprints[name] = dict(chars=len(expected), bytes=len(expected.encode()),
                                  sha256=hashlib.sha256(expected.encode()).hexdigest())
        for mode, encode in [('str', cjson5.dumps), ('bytes', cjson5.dumps_bytes)]:
            for variant, extra in variants:
                call = lambda value=value, encode=encode, extra=extra: encode(value, **options, **extra)
                assert call() == (expected if mode == 'str' else expected.encode())
                cases[f'{name}/{mode}/{variant}'] = call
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
    core = Path(cjson5._core.__file__)
    result = dict(label=args.label, package_version=version('cjson5'), python=sys.version,
                  platform=platform.platform(), metadata_redacted=True,
                  git_commit=subprocess.check_output(['git', 'rev-parse', 'HEAD'], text=True).strip(),
                  git_dirty=bool(subprocess.check_output(['git', 'status', '--porcelain'], text=True)),
                  facade='src/cjson5/__init__.py', extension=core.name,
                  extension_sha256=hashlib.sha256(core.read_bytes()).hexdigest(),
                  harness_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                  source_hashes={str(path.relative_to(root)): hashlib.sha256(path.read_bytes()).hexdigest()
                                 for path in sorted((root / 'src').rglob('*'))
                                 if path.suffix in ('.py', '.pyi', '.cpp', '.hpp')},
                  fingerprints=fingerprints, loops=loops, samples_us=samples,
                  median_us={name: statistics.median(rows) for name, rows in samples.items()})
    Path(args.output).write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result['median_us'], indent=2))


if __name__ == '__main__':
    main()
