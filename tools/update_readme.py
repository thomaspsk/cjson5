"""Render/check the README comparison against the current version's full report.

No benchmarks run here. After retaining a new measured report, use
python tools/update_readme.py --report benchmarks/results/REPORT.json.
Local verification and maintenance CI use --check.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import sys
import tomllib


ROOT = Path(__file__).resolve().parents[1]
if __package__ in (None, ''):
    sys.path.insert(0, str(ROOT))
from benchmarks import libraries


BEGIN = '<!-- BEGIN GENERATED BENCHMARK COMPARISON -->'
END = '<!-- END GENERATED BENCHMARK COMPARISON -->'
REPORT = re.compile(r'^<!-- benchmark-report: (benchmarks/results/[^\n<>]+\.json) -->$', re.M)
NAMES = {'cjson5': 'cjson5', 'meteorjson': 'MeteorJSON', 'json': 'Python’s `json`',
         'orjson': 'orjson', 'ujson': 'ujson', 'rapidjson': 'python-rapidjson',
         'msgspec': 'msgspec', 'pyjson5': 'pyjson5'}


def input_hashes(root):
    paths = [root / name for name in ('pyproject.toml', 'setup.py', 'requirements/build.txt',
                                      'requirements/benchmarks.txt', 'benchmarks/libraries.py')]
    paths += [path for path in (root / 'src').rglob('*')
              if path.suffix in ('.py', '.pyi', '.cpp', '.hpp')]
    # Git may check text out as CRLF on Windows. Ignore only that transport
    # difference; source, version and build changes must still invalidate it.
    return {path.relative_to(root).as_posix(): hashlib.sha256(
                path.read_bytes().replace(b'\r\n', b'\n')).hexdigest()
            for path in sorted(paths)}


def render(report, report_path, version):
    if report['versions'].get('cjson5') != version or report.get('label') != f'v{version}':
        raise ValueError(f'README benchmark report must measure project.version {version}; '
                         'rerun the suite, do not relabel an old report')
    if (report.get('count'), report.get('repeat'), report.get('memory_repeat'),
            report.get('target_ms')) != (100000, 5, 3, 50):
        raise ValueError('README requires the full default benchmark protocol')
    rows = libraries.report_rows(report)
    expected = set(libraries.selected_jobs(libraries.CASES, libraries.OPERATIONS, libraries.LIBRARIES))
    if set(rows) != expected or set(report['versions']) != set(libraries.LIBRARIES):
        raise ValueError('README requires all eight libraries and the complete default suite')
    if not report.get('metadata_redacted') or not report.get('build_log_sha256'):
        raise ValueError('Retain a reviewed/redacted report with actual build evidence')
    commit = report.get('git_commit', '')
    if not re.fullmatch(r'[0-9a-f]{40}', commit):
        raise ValueError('Missing measured source commit')
    base = 'https://github.com/thomaspsk/cjson5/blob/main/'
    lines = [BEGIN, f'<!-- benchmark-report: {report_path} -->', '',
             f'### {version} comparison', '',
             f'For 10,000 nested records as UTF-8 JSON, **cjson5 {version}**',
             f'(tag name `v{version}`) was measured from source commit `{commit[:7]}`.',
             'Publication status is recorded in [installation and release status](#installation-and-release-status).',
             'Each encode produces compact UTF-8 bytes. This cross-library harness',
             'retains its text-to-UTF-8 adapter for cjson5. The benchmark guide',
             'separately records direct `dumps_bytes` and native-type workloads.', '',
             '| Library | Decode | Decode peak | Decoded size | Encode | Encode peak |',
             '| --- | ---: | ---: | ---: | ---: | ---: |']
    def mib(value):
        return 'n/a' if value is None else f'{value / 2**20:.2f} MiB'
    for name in sorted(libraries.LIBRARIES, key=lambda name: rows['records', 'loads_bytes', name]['median_seconds']):
        decode, encode = (rows['records', op, name] for op in ('loads_bytes', 'dumps_bytes'))
        label = f'**cjson5 ({version})**' if name == 'cjson5' else NAMES[name]
        lines.append(f"| {label} | {decode['median_seconds'] * 1000:.2f} ms | "
                     f"{mib(decode['median_peak_rss_bytes'])} | {mib(decode['median_retained_bytes'])} | "
                     f"{encode['median_seconds'] * 1000:.2f} ms | {mib(encode['median_peak_rss_bytes'])} |")
    lines += ['', '**Peak** includes the whole Python process. **Decoded size** estimates distinct',
              'returned objects, counting shared strings once. All rows come from the same',
              f"{report['started_utc'][:10]} run on {report['platform'].split('-')[0]} {report['machine']} with CPython {report['python'].split()[0]}:",
              'five timing rounds and three memory probes per row. These are workload-specific',
              'medians, not a general speed guarantee.',
              f'[Measured versions, samples and build identity]({base}{report_path}) ·',
              f'[All workloads and measurement limits]({base}docs/benchmarking.md#{version.replace(".", "")}-candidate).',
              '', END]
    return '\n'.join(lines)


def updated_readme(root, report_path=None):
    path = root / 'README.md'
    text = path.read_text(encoding='utf-8')
    if text.count(BEGIN) != 1 or text.count(END) != 1 or text.index(BEGIN) > text.index(END):
        raise ValueError('README must contain exactly one ordered generated benchmark block')
    start, end = text.index(BEGIN), text.index(END) + len(END)
    if report_path is None:
        matches = REPORT.findall(text[start:end])
        if len(matches) != 1:
            raise ValueError('README benchmark block must select exactly one measured report')
        report_path = matches[0]
    relative = Path(report_path)
    resolved = (root / relative).resolve()
    if relative.is_absolute() or not resolved.is_relative_to((root / 'benchmarks/results').resolve()):
        raise ValueError('README report must be a repository file under benchmarks/results')
    report_path = resolved.relative_to(root.resolve()).as_posix()
    version = tomllib.loads((root / 'pyproject.toml').read_text(encoding='utf-8'))['project']['version']
    report = json.loads(resolved.read_text(encoding='utf-8'))
    if report.get('source_hashes') != input_hashes(root):
        raise ValueError('Measured library/build/harness inputs changed; rerun the full suite '
                         'and retain its source_hashes, do not relabel old measurements')
    return text[:start] + render(report, report_path, version) + text[end:]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report', help='Select a newly measured, reviewed full-suite report')
    parser.add_argument('--check', action='store_true', help='Fail for a stale version, report or rendered table')
    args = parser.parse_args(argv)
    try:
        expected = updated_readme(ROOT, args.report)
        path = ROOT / 'README.md'
        if args.check:
            if expected != path.read_text(encoding='utf-8'):
                raise ValueError('README benchmarks are stale; run python tools/update_readme.py '
                                 '(use --report for a newly measured version)')
            print('README benchmark version and generated comparison match the retained report')
        else:
            path.write_text(expected, encoding='utf-8')
            print('Updated README benchmark comparison from the retained report')
    except (OSError, ValueError, KeyError, TypeError) as error:
        print(f'README benchmark check failed: {error}', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
