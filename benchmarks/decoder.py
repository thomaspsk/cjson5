"""Reproducible end-to-end M1 time/peak RSS observations; no pass thresholds.

Run from an environment with this checkout installed:
    python benchmarks/decoder.py --count 100000 --repeat 3
Each measurement uses a fresh process; input, arena and result may coexist.
ru_maxrss units are normalized for Linux/macOS. No speed comparison is implied.
"""
import argparse
import json
import os
import platform
import resource
import statistics
import subprocess
import sys
import time


def child(case, count):
    import cjson5
    unit = 1 if sys.platform == 'darwin' else 1024
    baseline = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * unit
    if case == 'numbers':
        source = '[' + ','.join(str(i) for i in range(count)) + ']'
    elif case == 'strings':
        source = '[' + ','.join(["'π😀text'"] * count) + ']'
    else:
        source = '/*' + 'a' * (count * 10) + '*/0'
    start = time.perf_counter()
    result = cjson5.loads(source)
    elapsed = time.perf_counter() - start
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * unit
    print(json.dumps(dict(case=case, chars=len(source), seconds=elapsed,
                          baseline_bytes=baseline, peak_bytes=peak,
                          peak_growth_per_source_char=(peak - baseline) / len(source))))
    del result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--count', type=int, default=100000)
    parser.add_argument('--repeat', type=int, default=3)
    parser.add_argument('--child', choices=['numbers', 'strings', 'comments'])
    args = parser.parse_args()
    if args.child:
        child(args.child, args.count)
        return
    print(json.dumps(dict(python=sys.version, platform=platform.platform(),
                          executable=sys.executable, count=args.count, repeat=args.repeat)))
    for case in ('numbers', 'strings', 'comments'):
        rows = [json.loads(subprocess.check_output(
            [sys.executable, os.path.abspath(__file__), '--child', case, '--count', str(args.count)],
            text=True)) for _ in range(args.repeat)]
        print(json.dumps(dict(case=case, samples=rows,
                              median_seconds=statistics.median(row['seconds'] for row in rows))))


if __name__ == '__main__':
    main()
