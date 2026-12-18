"""Matched Unicode and call-overhead measurements; no HTTP inference or gates.

Run with --output PATH. Five alternating timing rounds, calibrated loops.
Inputs are public synthetic data. Optional references are not needed.
"""
import argparse
import hashlib
from importlib.metadata import version
import json
from pathlib import Path
import platform
import statistics
import subprocess
import sys
import timeit


def main():
    import cjson5
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    count = 2000
    payloads = {
        'latin1_unique': [{'clé': i, 'texte': 'café-' + str(i)} for i in range(count)],
        'bmp_unique': [{'编号': i, '名字': '測試-' + str(i)} for i in range(count)],
        'astral_unique': [{'id': i, 'text': 'π😀-' + str(i)} for i in range(count)],
        'astral_repeated': [{'id': i, 'text': 'π😀\n"'} for i in range(count)],
        'unicode_long': {'text': '測試π😀' * 20000},
    }
    cases = {}
    for name, graph in payloads.items():
        text = json.dumps(graph, ensure_ascii=False, separators=(',', ':'))
        binary = text.encode()
        escaped = json.dumps(graph, ensure_ascii=True, separators=(',', ':'))
        for suffix, source in [('text', text), ('utf8', binary), ('escaped', escaped)]:
            cases[name + '_' + suffix] = lambda source=source: cjson5.loads(source, strict_json=True)
            assert cases[name + '_' + suffix]() == graph
    text = '{"ok":true,"id":123}'
    cases.update({
        'tiny_loads_text': lambda: cjson5.loads(text),
        'tiny_loads_utf8': lambda: cjson5.loads(text.encode()),
        'tiny_dumps': lambda: cjson5.dumps({'ok': True, 'id': 123}),
        'tiny_dumps_bytes': lambda: cjson5.dumps_bytes({'ok': True, 'id': 123}),
        'tiny_configured': lambda: cjson5.dumps({'ok': True, 'id': 123}, ensure_ascii=False,
                                              allow_nan=False, separators=(',', ':')),
    })
    binary = text.encode()
    cases['tiny_loads_utf8'] = lambda: cjson5.loads(binary)
    timers = {name: timeit.Timer(call) for name, call in cases.items()}
    loops = {name: timer.autorange()[0] for name, timer in timers.items()}
    samples = {name: [] for name in cases}
    for round in range(5):
        for name in list(cases)[::1 if round % 2 == 0 else -1]:
            samples[name].append(timers[name].timeit(loops[name]) / loops[name] * 1e6)
    root = Path(__file__).resolve().parents[1]
    report = dict(metadata_redacted=True, package_version=version('cjson5'),
                  python=sys.version, platform=platform.platform(),
                  git_commit=subprocess.check_output(['git', 'rev-parse', 'HEAD'], text=True).strip(),
                  facade='src/cjson5/__init__.py', extension=Path(cjson5._core.__file__).name,
                  extension_sha256=hashlib.sha256(Path(cjson5._core.__file__).read_bytes()).hexdigest(),
                  harness_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                  source_hashes={str(path.relative_to(root)): hashlib.sha256(path.read_bytes()).hexdigest()
                                 for path in sorted((root/'src').rglob('*'))
                                 if path.suffix in ('.py', '.pyi', '.cpp', '.hpp')},
                  samples_us=samples,
                  median_us={name: statistics.median(rows) for name, rows in samples.items()})
    Path(args.output).write_text(json.dumps(report, indent=2)+'\n')
    print(json.dumps(report['median_us'], indent=2))


if __name__ == '__main__':
    main()
