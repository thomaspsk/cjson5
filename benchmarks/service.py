"""Local serialization microbenchmarks; no HTTP throughput inference.

Run: .venv/bin/python benchmarks/service.py --output PATH
Five alternating samples, calibrated loops, medians in microseconds. The payload
is synthetic and public. This does not require a reference library.
"""
import argparse
from dataclasses import dataclass
from datetime import date, datetime, timezone
import hashlib
import inspect
import json
from pathlib import Path
import platform
import statistics
import sys
import timeit
from uuid import UUID


def fallback(value):
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, UUID):
        return str(value)
    raise TypeError(type(value).__name__)


def main():
    import cjson5
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    entity = dict(id=UUID(int=123), created=datetime(2026, 1, 2, 3, 4, 5, 123456,
                  tzinfo=timezone.utc), day=date(2026, 1, 2), name='public test',
                  active=True, score=12.5, description='x' * 650, tags=['one', 'two'])
    page = [entity] * 100
    plain = json.loads(json.dumps(page, default=fallback))
    document = json.dumps(plain, separators=(',', ':'))
    options = dict(ensure_ascii=False, separators=(',', ':'))
    cases = {
        'small_encode': lambda: cjson5.dumps({'ok': True, 'id': 123}),
        'small_decode': lambda: cjson5.loads('{"ok":true,"id":123}'),
        'page_plain': lambda: cjson5.dumps(plain, **options),
        'page_unused_default': lambda: cjson5.dumps(plain, default=fallback, **options),
        'page_default': lambda: cjson5.dumps(page, default=fallback, **options),
        'page_decode_str': lambda: cjson5.loads(document),
        'page_decode_bytes': lambda: cjson5.loads(document.encode()),
    }
    if 'native_types' in inspect.signature(cjson5.dumps).parameters:
        cases['page_native_types'] = lambda: cjson5.dumps(page, native_types=True, **options)
        cases['page_bytes'] = lambda: cjson5.dumps_bytes(page, native_types=True, **options)
        cases['page_strict_decode'] = lambda: cjson5.loads(document, strict_json=True)
        assert cjson5.dumps(page, native_types=True, **options) == document
        assert cjson5.dumps_bytes(page, native_types=True, **options) == document.encode()
    binary = document.encode()
    cases['page_decode_bytes'] = lambda: cjson5.loads(binary)
    timers = {name: timeit.Timer(call) for name, call in cases.items()}
    loops = {name: timer.autorange()[0] for name, timer in timers.items()}
    samples = {name: [] for name in cases}
    for round in range(5):
        for name in list(cases)[::1 if round % 2 == 0 else -1]:
            samples[name].append(timers[name].timeit(loops[name]) / loops[name] * 1e6)
    root = Path(__file__).resolve().parents[1]
    sources = {str(path.relative_to(root)): hashlib.sha256(path.read_bytes()).hexdigest()
               for path in sorted((root / 'src').rglob('*'))
               if path.suffix in ('.py', '.pyi', '.cpp', '.hpp')}
    result = dict(harness_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                  source_hashes=sources, python=sys.version, platform=platform.platform(), metadata_redacted=True, facade='src/cjson5/__init__.py',
                  core=Path(cjson5._core.__file__).name, page_chars=len(document), samples_us=samples,
                  median_us={name: statistics.median(rows) for name, rows in samples.items()})
    with open(args.output, 'w') as stream:
        json.dump(result, stream, indent=2)
        stream.write('\n')
    print(json.dumps(result['median_us'], indent=2))


if __name__ == '__main__':
    main()
