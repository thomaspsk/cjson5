"""Measure valid-input overhead of the 0.1.10 decode correctness policies.

Use a separately built source root for each version. No HTTP throughput claim.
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
import sys
import time
import tomllib

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from benchmarks.decoding import workloads


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-root', type=Path, required=True)
    parser.add_argument('--source-commit', required=True)
    parser.add_argument('--working-diff', action='store_true')
    parser.add_argument('--publication', choices=('published', 'pending'), default='pending')
    parser.add_argument('--build-log', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    assert len(args.source_commit) == 40 and all(c in '0123456789abcdef' for c in args.source_commit)
    root = args.source_root.resolve()
    sys.path.insert(0, str(root / 'src'))
    import cjson5
    expected_version = tomllib.loads((root / 'pyproject.toml').read_text())['project']['version']
    assert version('cjson5') == expected_version
    assert Path(cjson5._core.__file__).resolve().is_relative_to(root)
    data = {k:v for k,v in workloads().items() if k in ('tiny', 'bulk', 'unicode', 'escaped')}
    calls = {}
    for name, text in data.items():
        expected = json.loads(text)
        for mode, source in [('str', text), ('bytes', text.encode())]:
            for strict in (False, True):
                call = lambda source=source, strict=strict: cjson5.loads(source, strict_json=strict)
                assert call() == expected
                calls[f'{name}/{mode}/' + ('strict' if strict else 'json5')] = call
    started = datetime.now(timezone.utc).isoformat()
    loops, samples = {}, {key: [] for key in calls}
    for key, call in calls.items():
        count = 1
        while True:
            start = time.perf_counter_ns()
            for _ in range(count):
                call()
            elapsed = (time.perf_counter_ns() - start) / 1e9
            if elapsed >= .01:
                break
            count *= 2
        loops[key] = max(1, int(count * .05 / elapsed))
    for round in range(7):
        for key in list(calls)[::1 if round % 2 == 0 else -1]:
            start = time.perf_counter_ns()
            for _ in range(loops[key]):
                calls[key]()
            samples[key].append((time.perf_counter_ns() - start) / loops[key] / 1000)
    digest = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
    result = dict(package_version=expected_version, label='v' + expected_version,
        planned_tag='v' + expected_version, publication=args.publication, build_kind='local source build',
        started_utc=started, finished_utc=datetime.now(timezone.utc).isoformat(),
        python=sys.version, platform=platform.platform(), metadata_redacted=True,
        source_commit=args.source_commit, working_diff=args.working_diff,
        extension_sha256=digest(Path(cjson5._core.__file__)),
        source_hashes={str(p.relative_to(root)):digest(p) for p in sorted((root/'src').rglob('*'))
                       if p.suffix in ('.py', '.pyi', '.cpp', '.hpp')},
        harness_sha256=digest(Path(__file__)), fixtures_harness_sha256=digest(Path(__file__).with_name('decoding.py')),
        build_log_sha256=digest(args.build_log), rounds=7, target_ms=50,
        fixture_sha256={k:hashlib.sha256(v.encode()).hexdigest() for k,v in data.items()},
        build_environment={k:('sha256:' + hashlib.sha256(os.environ[k].encode()).hexdigest() if os.environ.get(k) else None)
                           for k in ('CC','CXX','CFLAGS','CXXFLAGS','LDFLAGS')},
        loops=loops, samples_us=samples, median_us={k:statistics.median(v) for k,v in samples.items()})
    args.output.write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result['median_us'], indent=2))


if __name__ == '__main__':
    main()
