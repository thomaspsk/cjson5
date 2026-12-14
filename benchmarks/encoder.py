"""End-to-end synchronous encode timings and peak RSS on Linux/macOS.

python benchmarks/encoder.py --count 100000 --repeat 3
Fresh subprocess per sample, no warmup or pass thresholds. Includes graph creation
in peak RSS; timing includes snapshotting, native copying/rendering and str creation.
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
        value = list(range(count))
    elif case == 'strings':
        value = ['π😀text'] * count
    else:
        value = {str(i): i for i in range(count)}
    start = time.perf_counter()
    output = cjson5.dumps(value)
    elapsed = time.perf_counter() - start
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * unit
    print(json.dumps(dict(case=case, chars=len(output), seconds=elapsed,
                          baseline_bytes=baseline, peak_bytes=peak,
                          peak_growth_per_output_char=(peak - baseline) / len(output))))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--count', type=int, default=100000)
    parser.add_argument('--repeat', type=int, default=3)
    parser.add_argument('--child', choices=['numbers', 'strings', 'objects'])
    args = parser.parse_args()
    if args.child:
        child(args.child, args.count)
        return
    print(json.dumps(dict(python=sys.version, platform=platform.platform(),
                          executable=sys.executable, count=args.count, repeat=args.repeat)))
    for case in ('numbers', 'strings', 'objects'):
        rows = [json.loads(subprocess.check_output(
            [sys.executable, os.path.abspath(__file__), '--child', case, '--count', str(args.count)],
            text=True)) for _ in range(args.repeat)]
        print(json.dumps(dict(case=case, samples=rows,
                              median_seconds=statistics.median(row['seconds'] for row in rows))))


if __name__ == '__main__':
    main()
