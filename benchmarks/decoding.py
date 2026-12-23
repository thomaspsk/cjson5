"""Frozen decoding workloads and API overhead controls for planned v0.1.9.

Five alternating calibrated rounds; fixture construction/checks excluded.
The phase driver imports these same ASCII fixtures. No HTTP capacity inference.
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


def workloads():
    row = dict(id='00000000-0000-0000-0000-00000000007b',
               created='2026-01-02T03:04:05+00:00', name='synthetic entity',
               active=True, score=12.5, description='x' * 650, tags=['one', 'two'])
    graphs = {'tiny': {'ok': True, 'id': 123}, 'empty': {},
              'bulk': [dict(row, index=i) for i in range(200)],
              'bulk_unique': [dict(row, index=i, name=f'entity {i}',
                                   description=str(i).zfill(6) + 'x' * 644) for i in range(200)],
              'large': [dict(row, index=i) for i in range(2000)],
              'integers': list(range(20000)),
              'floats': [i / 8 for i in range(20000)],
              'unique': [{f'key{i}': f'value{i}'} for i in range(2000)],
              'unicode': [dict(row, name='café 世界 🙂') for _ in range(200)],
              'escaped': [dict(row, name='quote" slash\\ line\n') for _ in range(200)]}
    return {name: json.dumps(value, ensure_ascii=False, separators=(',', ':'))
            for name, value in graphs.items()}


def main():
    import cjson5
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path)
    parser.add_argument('--build-log', type=Path)
    parser.add_argument('--label', required=True)
    parser.add_argument('--profile', choices=tuple(workloads()))
    parser.add_argument('--seconds', type=float, default=120)
    args = parser.parse_args()
    started = datetime.now(timezone.utc).isoformat()
    data = workloads()
    if args.profile:
        source = data[args.profile].encode()
        print(f'pid={os.getpid()}', flush=True)
        end = time.monotonic() + args.seconds
        while time.monotonic() < end:
            cjson5.loads(source, strict_json=True)
        return
    if not args.output:
        parser.error('--output required')
    import meteorjson
    calls, fingerprints = {}, {}
    for name, text in data.items():
        expected = json.loads(text)
        wire = text.encode()
        fingerprints[name] = dict(chars=len(text), bytes=len(wire),
                                  sha256=hashlib.sha256(wire).hexdigest())
        for mode, value in [('str', text), ('bytes', wire)]:
            for strict in (False, True):
                call = lambda value=value, strict=strict: cjson5.loads(value, strict_json=strict)
                assert call() == expected
                calls[f'{name}/{mode}/'+('strict' if strict else 'json5')] = call
            for library, decode in [('meteorjson', meteorjson.loads), ('stdlib', json.loads)]:
                call = lambda value=value, decode=decode: decode(value)
                assert call() == expected
                calls[f'{name}/{mode}/{library}'] = call
        call = lambda wire=wire: cjson5._core.decode_default(wire, cjson5._decode_policy,
            cjson5.JSON5DecodeError, cjson5.JSON5LimitError, True)
        assert call() == expected
        calls[f'{name}/bytes/core'] = call
    loops, samples = {}, {key: [] for key in calls}
    for key, call in calls.items():
        count = 1
        while True:
            start = time.perf_counter()
            for _ in range(count): call()
            elapsed = time.perf_counter() - start
            if elapsed >= .01: break
            count *= 2
        loops[key] = max(1, int(count * .05 / elapsed))
    for round in range(5):
        for key in list(calls)[::1 if round % 2 == 0 else -1]:
            start = time.perf_counter_ns()
            for _ in range(loops[key]): calls[key]()
            samples[key].append((time.perf_counter_ns() - start) / loops[key] / 1000)
    root = Path(__file__).resolve().parents[1]
    assert Path(cjson5._core.__file__).resolve().is_relative_to(root)
    digest = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
    result = dict(label=args.label, planned_tag='v0.1.9', publication='pending',
        started_utc=started, finished_utc=datetime.now(timezone.utc).isoformat(),
        versions={name: version(name) for name in ('cjson5', 'meteorjson')},
        python=sys.version, platform=platform.platform(), metadata_redacted=True,
        git_commit=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),
        git_dirty=bool(subprocess.check_output(['git','status','--porcelain'],text=True)),
        extension_sha256=digest(Path(cjson5._core.__file__)),
        source_hashes={str(p.relative_to(root)):digest(p) for p in sorted((root/'src').rglob('*'))
                       if p.suffix in ('.py','.pyi','.cpp','.hpp')},
        harness_sha256=digest(Path(__file__)),
        build_log_sha256=digest(args.build_log) if args.build_log else None,
        fingerprints=fingerprints, loops=loops, samples_us=samples,
        median_us={key:statistics.median(values) for key,values in samples.items()})
    args.output.write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result['median_us'],indent=2))


if __name__ == '__main__': main()
