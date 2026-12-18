"""Versioned local JSON/JSON5 benchmarks and comparisons over time.

Run with the checkout's venv Python, --repo CHECKOUT --output DIRECTORY.
Optional references: requirements/benchmarks.txt. See docs/benchmarking.md.
"""
import argparse
import csv
import gc
import hashlib
import importlib
import importlib.metadata
import json
import math
import os
from pathlib import Path
import platform
import random
import statistics
import subprocess
import sys
import sysconfig
import time
from datetime import datetime, timezone

CASES = ('tiny', 'numbers', 'floats', 'arrays', 'objects', 'strings', 'records', 'long_string', 'deep',
         'json5_config', 'json5_records')
OPERATIONS = ('loads_str', 'loads_bytes', 'dumps_default', 'dumps_text', 'dumps_bytes')
LIBRARIES = ('cjson5', 'meteorjson', 'json', 'orjson', 'ujson', 'rapidjson', 'msgspec', 'pyjson5')
DISTRIBUTIONS = dict(cjson5='cjson5', meteorjson='meteorjson', json=None,
                     orjson='orjson', ujson='ujson', rapidjson='python-rapidjson',
                     msgspec='msgspec', pyjson5='pyjson5')
CORPUS_VERSION = 1
PROTOCOL_VERSION = 1
# Additive, measured after the existing RSS sample. Older reports omit it.
RETAINED_SIZE_VERSION = 1
ROOT = Path(__file__).resolve().parents[1]


def workload(case, count):
    case = {'json5_config': 'tiny', 'json5_records': 'records'}.get(case, case)
    if case == 'tiny':
        return dict(port=8080, tags=['dev'], enabled=True)
    if case == 'numbers':
        return list(range(count))
    if case == 'floats':
        return [i * 0.125 - count / 16 for i in range(count)]
    if case == 'arrays':
        return [[i, True, None] for i in range(count)]
    if case == 'singletons':
        return [[0] for _ in range(count)]
    if case == 'objects':
        return {'key' + str(i): i for i in range(count)}
    if case == 'strings':
        return ['π😀text\n' + str(i) for i in range(count)]
    if case == 'records':
        return [dict(id=i, name='item-' + str(i), active=i % 2 == 0,
                     score=i * 0.125, tags=['alpha', 'beta'],
                     metadata=dict(region='north', retries=i % 4))
                for i in range(max(1, count // 10))]
    if case == 'long_string':
        return {'text': 'abcπ😀\n\t"\\' * count}
    if case == 'deep':
        value = 0
        for _ in range(min(count, 100)):
            value = [value]
        return value
    raise ValueError(case)


def source_for(case, value):
    if case == 'json5_config':
        return "// configuration\n{port:+8080,tags:['dev',],enabled:true,}"
    if case == 'json5_records':
        return '/* JSON5 records */[\n' + ',\n'.join(
            "// row\n{id:+%d,name:'item-%d',active:%s,score:%s,tags:['alpha','beta',],"
            "metadata:{region:'north',retries:0x%x,},}" %
            (item['id'], item['id'], str(item['active']).lower(), repr(item['score']), item['metadata']['retries'])
            for item in value) + ',\n]'
    return json.dumps(value, ensure_ascii=False, separators=(',', ':'), allow_nan=False)


def operation_for(lib, name, value, source, binary):
    library = lib.__name__
    loads = lib.json.decode if library == 'msgspec' else getattr(lib, 'loads', None)
    dumps = lib.json.encode if library == 'msgspec' else getattr(lib, 'dumps', None)
    if library == 'pyjson5':
        if name == 'loads_str':
            return lambda: lib.decode(source, maxdepth=512)
        if name == 'loads_bytes':
            return lambda: lib.decode_utf8(binary, maxdepth=512)
        if name == 'dumps_bytes':
            return lambda: lib.encode_bytes(value)
        return lambda: lib.encode(value)
    if name == 'loads_str':
        return lambda: loads(source)
    if name == 'loads_bytes':
        return lambda: loads(binary)
    if name == 'dumps_default':
        return lambda: dumps(value)
    if library in ('cjson5', 'json', 'ujson', 'rapidjson'):
        options = dict(ensure_ascii=False, allow_nan=False)
        if library in ('cjson5', 'json'):
            options['separators'] = (',', ':')
        if library == 'ujson':
            options['escape_forward_slashes'] = False
        def compact():
            return dumps(value, **options)
        if name == 'dumps_text':
            return compact
        return lambda: compact().encode('utf-8')
    if name == 'dumps_text':
        return lambda: dumps(value).decode('utf-8')
    return lambda: dumps(value)


def peak_rss():
    try:
        import resource
    except ImportError:
        return None  # Unavailable on Windows; do not substitute another metric.
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * (1 if sys.platform == 'darwin' else 1024)


def retained_bytes(result):
    """Size of the returned JSON graph, counting shared objects once."""
    seen = set()
    pending = [result]
    total = 0
    while pending:
        obj = pending.pop()
        identity = id(obj)
        if identity in seen:
            continue
        seen.add(identity)
        total += sys.getsizeof(obj)
        if isinstance(obj, dict):
            pending.extend(obj.keys())
            pending.extend(obj.values())
        elif isinstance(obj, list):
            pending.extend(obj)
    return total


def validate(result, value, operation):
    if operation.startswith('loads'):
        valid = result == value
    else:
        valid = json.loads(result) == value
    if not valid:
        raise AssertionError('benchmark result differs from the reference value')


def child(args):
    lib = importlib.import_module(args.library)
    value = workload(args.case, args.count)
    source = source_for(args.case, value)
    binary = source.encode('utf-8')
    operation = operation_for(lib, args.operation, value, source, binary)
    gc.collect()
    baseline = peak_rss()
    if args.measure == 'memory':
        result = operation()
        peak = peak_rss()
        validate(result, value, args.operation)
        return dict(baseline_peak_rss_bytes=baseline, peak_rss_bytes=peak,
                    additional_peak_bytes=max(0, peak - baseline) if peak is not None else None,
                    retained_bytes=retained_bytes(result),
                    source_bytes=len(binary))
    # A discarded warmup also calibrates the batch. GC stays enabled.
    start = time.perf_counter_ns()
    result = operation()
    warmup_ns = time.perf_counter_ns() - start
    validate(result, value, args.operation)
    del result
    calibration_calls = 20 if warmup_ns < 100000 else 0
    if calibration_calls:
        start = time.perf_counter_ns()
        for _ in range(calibration_calls):
            result = operation()
            del result
        warmup_ns = (time.perf_counter_ns() - start) / calibration_calls
    iterations = min(200000, max(1, math.ceil(args.target_ms * 1e6 / max(1, warmup_ns))))
    start = time.perf_counter_ns()
    for _ in range(iterations):
        result = operation()
        # Time result destruction consistently for both libraries.
        del result
    elapsed_ns = time.perf_counter_ns() - start
    # Untimed output validation and size accounting.
    result = operation()
    validate(result, value, args.operation)
    output_bytes = len(result.encode('utf-8') if isinstance(result, str) else result) if args.operation.startswith('dumps') else None
    return dict(seconds=elapsed_ns / 1e9 / iterations, iterations=iterations,
                calibration_calls=calibration_calls,
                batch_seconds=elapsed_ns / 1e9, warmup_seconds=warmup_ns / 1e9,
                source_chars=len(source), source_bytes=len(binary),
                source_sha256=hashlib.sha256(binary).hexdigest(),
                output_bytes=output_bytes,
                output_sha256=(hashlib.sha256(result.encode('utf-8') if isinstance(result, str) else result).hexdigest()
                               if args.operation.startswith('dumps') else None),
                result_type=type(result).__name__)


def command(*args, cwd=None):
    try:
        return subprocess.check_output(args, cwd=cwd, text=True, stderr=subprocess.DEVNULL).strip()
    except (OSError, subprocess.CalledProcessError):
        return None


def semantics(libraries):
    cases = {
        'comments': '{"x":/* comment */1}',
        'unquoted_keys': '{x:1}',
        'single_quotes': "{'x':'value'}",
        'trailing_comma': '{"x":1,}',
        'hex_integer': '{"x":0xff}',
        'leading_plus': '{"x":+1}',
        'infinity': '{"x":Infinity}',
        'large_integer_2pow80_plus1': '{"x":1208925819614629174706177}',
        'isolated_surrogate': '{"x":"\\ud800"}',
        'duplicate_keys': '{"x":1,"x":2}',
        'invalid_trailing_text': '{"x":1} garbage',
    }
    result = {}
    for name in libraries:
        lib = importlib.import_module(name)
        rows = result[name] = {}
        for label, source in cases.items():
            try:
                value = operation_for(lib, 'loads_str', None, source, source.encode('utf-8'))()
                rows[label] = dict(accepted=True, value_repr=repr(value),
                                   inner_type=type(value['x']).__name__)
            except Exception as error:
                rows[label] = dict(accepted=False, exception=type(error).__name__)
        for label, value in [('encode_large_integer', 2 ** 80), ('encode_nonfinite', float('inf'))]:
            try:
                rows[label] = dict(accepted=True, value_repr=repr(operation_for(lib, 'dumps_default', {'x': value}, '', b'')()))
            except Exception as error:
                rows[label] = dict(accepted=False, exception=type(error).__name__)
    return result


def selected_jobs(cases, operations, libraries):
    return [(case, op, lib) for case in cases for op in operations for lib in libraries
            if not case.startswith('json5_') or
            (lib in ('cjson5', 'pyjson5') and op.startswith('loads'))]


def median_available(samples, name):
    values = [sample[name] for sample in samples if sample[name] is not None]
    return statistics.median(values) if values else None


def write_summary(report, path):
    """Portable flat history data; retain full samples in the sibling JSON."""
    fields = ('case', 'operation', 'library', 'version', 'cjson5_version', 'git_commit',
              'source_bytes', 'output_bytes', 'median_ms', 'min_ms', 'max_ms',
              'peak_rss_bytes', 'additional_peak_bytes', 'retained_bytes')
    with path.open('w', encoding='utf-8', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        for row in report['results']:
            writer.writerow(dict(case=row['case'], operation=row['operation'], library=row['library'],
                version=report['versions'][row['library']], cjson5_version=report['versions']['cjson5'],
                git_commit=report['git_commit'], source_bytes=row['samples'][0]['source_bytes'],
                output_bytes=row['samples'][0]['output_bytes'], median_ms=row['median_seconds'] * 1000,
                min_ms=row['min_seconds'] * 1000, max_ms=row['max_seconds'] * 1000,
                peak_rss_bytes=row['median_peak_rss_bytes'],
                additional_peak_bytes=row['median_additional_peak_bytes'],
                retained_bytes=row.get('median_retained_bytes')))


def report_rows(report):
    if not isinstance(report, dict) or report.get('schema') != 1 or not report.get('versions'):
        raise ValueError('expected a complete library benchmark report (schema 1)')
    retained_version = report.get('retained_size_version')
    if retained_version not in (None, RETAINED_SIZE_VERSION):
        raise ValueError('unsupported retained size version')
    if report.get('package_artifact') and report.get('package_mode') != 'installed':
        raise ValueError('a checkout cannot claim a wheel artifact')
    rows = {}
    for row in report['results']:
        key = (row['case'], row['operation'], row['library'])
        if key in rows:
            raise ValueError(f'duplicate result: {key}')
        samples = row['samples']
        if not samples or len(samples) != report['repeat']:
            raise ValueError(f'incomplete timing samples: {key}')
        seconds = [sample['seconds'] for sample in samples]
        if any(not math.isfinite(value) or value <= 0 for value in seconds):
            raise ValueError(f'invalid timing samples: {key}')
        if not math.isclose(statistics.median(seconds), row['median_seconds'], rel_tol=1e-12):
            raise ValueError(f'invalid median: {key}')
        for field in ('source_sha256', 'source_chars', 'source_bytes', 'output_bytes',
                      'output_sha256', 'result_type'):
            if any(sample[field] != samples[0][field] for sample in samples):
                raise ValueError(f'unstable {field}: {key}')
        if row['library'] not in report['versions']:
            raise ValueError(f'missing library version: {key}')
        if len(row['memory_samples']) != report.get('memory_repeat', 3):
            raise ValueError(f'incomplete memory samples: {key}')
        if retained_version:
            sizes = [sample.get('retained_bytes') for sample in row['memory_samples']]
            if any(type(n) is not int or n <= 0 for n in sizes):
                raise ValueError(f'invalid retained size: {key}')
            if row['median_retained_bytes'] != (statistics.median(sizes) if sizes else None):
                raise ValueError(f'invalid retained size median: {key}')
        rows[key] = row
    if not rows:
        raise ValueError('empty benchmark report')
    return rows


def compare_reports(before, after, *, allow_context_change=False, max_regression_percent=None):
    """Reject unlike workloads; expose environment/version changes explicitly.

    Corpus/protocol 1 includes the archived 2026-12-16 report, which predates the
    explicit protocol_version and memory_repeat fields. The measured code path
    is unchanged. Harness/native hashes and cjson5 versions may change by design.
    """
    old, new = report_rows(before), report_rows(after)
    for field, default in (('schema', None), ('corpus_version', None), ('protocol_version', 1),
                           ('count', None)):
        if before.get(field, default) != after.get(field, default):
            raise ValueError(f'incompatible comparison: {field}')
    if old.keys() != new.keys():
        raise ValueError('incompatible workload/library selection')
    changes = {}
    for field, default in (('python', None), ('platform', None), ('machine', None),
                           ('package_mode', 'checkout'),
                           ('cpu', None), ('ram_bytes', None), ('machine_id', None),
                           ('compiler', None), ('build_config', None), ('build_environment', None),
                           ('repeat', None), ('target_ms', None), ('warmup_calls', None),
                           ('memory_repeat', 3), ('gc_enabled', None), ('seed', None)):
        if before.get(field, default) != after.get(field, default):
            changes[field] = dict(before=before.get(field, default), after=after.get(field, default))
    old_versions = {key: value for key, value in before['versions'].items() if key != 'cjson5'}
    new_versions = {key: value for key, value in after['versions'].items() if key != 'cjson5'}
    if old_versions != new_versions:
        changes['reference_versions'] = dict(before=old_versions, after=new_versions)
    if changes and not allow_context_change:
        raise ValueError('incompatible context: ' + ', '.join(changes) +
                         '; review differences or use --allow-context-change for an exploratory comparison')
    comparisons = []
    for key, row in new.items():
        previous = old[key]
        first, last = previous['samples'][0], row['samples'][0]
        for field in ('source_sha256', 'source_chars', 'source_bytes', 'result_type'):
            if first[field] != last[field]:
                raise ValueError(f'incompatible {field}: {key}')
        output_changed = any(first[field] != last[field] for field in ('output_bytes', 'output_sha256'))
        ratio = row['median_seconds'] / previous['median_seconds']
        percent = (ratio - 1) * 100
        regress = (key[2] == 'cjson5' and max_regression_percent is not None and
                   percent > max_regression_percent)
        retained_before = previous.get('median_retained_bytes')
        retained_after = row.get('median_retained_bytes')
        delta = (retained_after - retained_before
                 if retained_before is not None and retained_after is not None else None)
        comparisons.append(dict(case=key[0], operation=key[1], library=key[2],
            before_version=before['versions'][key[2]], after_version=after['versions'][key[2]],
            before_seconds=previous['median_seconds'], after_seconds=row['median_seconds'],
            after_over_before=ratio, change_percent=percent, output_changed=output_changed,
            before_output_bytes=first['output_bytes'], after_output_bytes=last['output_bytes'],
            before_peak_rss_bytes=previous['median_peak_rss_bytes'],
            before_retained_bytes=retained_before, after_retained_bytes=retained_after,
            retained_delta_bytes=delta,
            after_peak_rss_bytes=row['median_peak_rss_bytes'], exceeds_threshold=regress))
    return dict(before_commit=before['git_commit'], after_commit=after['git_commit'],
                before_package=before.get('package_artifact'), after_package=after.get('package_artifact'),
                context_changes=changes, max_regression_percent=max_regression_percent,
                results=comparisons, passed=not any(row['exceeds_threshold'] for row in comparisons))


def package_origin(root, installed):
    import cjson5
    from cjson5 import _core
    package = Path(cjson5.__file__).resolve().parent
    native = Path(_core.__file__).resolve().parent
    if installed:
        dist = importlib.metadata.distribution('cjson5')
        expected = Path(dist.locate_file('cjson5')).resolve()
        direct = json.loads(dist.read_text('direct_url.json') or '{}')
        if direct.get('dir_info', {}).get('editable') or package != expected or native != expected:
            raise RuntimeError('installed mode requires cjson5 and _core from one non-editable distribution')
    elif package != root / 'src/cjson5' or native != root / 'src/cjson5':
        raise RuntimeError('cjson5 facade and _core must import from the requested checkout; rebuild it')
    return _core


def installation_artifact(path, version):
    if path is None:
        return None
    report = json.loads(path.read_text(encoding='utf-8'))
    entries = [item for item in report['install'] if item['metadata']['name'].lower() == 'cjson5']
    if len(entries) != 1 or entries[0]['metadata']['version'] != version:
        raise ValueError('installation report must identify the measured cjson5 version')
    info = entries[0]['download_info']
    # Retain identity, avoiding local install paths or URL query credentials.
    from urllib.parse import urlsplit, unquote
    filename = Path(unquote(urlsplit(info['url']).path)).name
    digest = info['archive_info']['hashes']['sha256']
    if not filename.endswith('.whl') or len(digest) != 64 or any(c not in '0123456789abcdef' for c in digest):
        raise ValueError('installation report must identify a wheel and its SHA-256')
    return dict(filename=filename, sha256=digest)


def package_hashes():
    """Hash the runtime modules after the sample so hashing cannot raise its RSS."""
    import cjson5
    root = Path(cjson5.__file__).resolve().parent
    hashes = {}
    for module in ('cjson5', 'cjson5._encoder', 'cjson5._async', 'cjson5._core'):
        path = Path(importlib.import_module(module).__file__).resolve()
        if path.parent != root:
            raise ValueError('mixed cjson5 module locations')
        hashes['cjson5/' + path.name] = hashlib.sha256(path.read_bytes()).hexdigest()
    return hashes


def verify_wheel(wheel, artifact, version, hashes):
    """Match pip's claim to an archive and the files used by this interpreter."""
    import zipfile
    if (wheel.name != artifact['filename'] or not wheel.name.startswith(f'cjson5-{version}-')
            or hashlib.sha256(wheel.read_bytes()).hexdigest() != artifact['sha256']):
        raise ValueError('wheel filename, version or SHA-256 differs from the installation report')
    try:
        with zipfile.ZipFile(wheel) as archive:
            names = archive.namelist()
            for name, expected in hashes.items():
                if names.count(name) != 1:
                    raise ValueError(f'wheel must contain one copy of {name}')
                with archive.open(name) as member:
                    actual = hashlib.file_digest(member, 'sha256').hexdigest()
                if actual != expected:
                    raise ValueError(f'wheel differs from imported module: {name}')
    except zipfile.BadZipFile as error:
        raise ValueError('invalid wheel archive') from error


def run_benchmarks(args):
    root = args.repo.resolve()
    if args.output.exists() and (not args.output.is_dir() or any(args.output.iterdir())):
        raise ValueError('--output must be a new or empty directory; retain earlier runs')
    # Preflight every selected dependency before creating a report. Never silently
    # skip an unavailable reference or require unselected optional packages.
    versions, imports = {}, {}
    for name in args.libraries:
        try:
            lib = importlib.import_module(name)
            versions[name] = (importlib.metadata.version(DISTRIBUTIONS[name]) if DISTRIBUTIONS[name]
                              else platform.python_version() + ' (stdlib)')
            imports[name] = lib.__file__
        except ImportError as error:
            if name == 'cjson5':
                raise RuntimeError('cjson5 unavailable; build the editable checkout as in docs/verification.md') from error
            raise RuntimeError(f'{name} unavailable; install requirements/benchmarks.txt '
                               'or select --libraries cjson5 json') from error
    _core = package_origin(root, args.installed_package)
    hashes = package_hashes()
    artifact = installation_artifact(args.installation_report, versions['cjson5'])
    if artifact:
        verify_wheel(args.wheel, artifact, versions['cjson5'], hashes)
    build_log = args.build_log.read_text(encoding='utf-8') if args.build_log else None
    args.output.mkdir(parents=True, exist_ok=True)
    report = dict(schema=1, corpus_version=CORPUS_VERSION, protocol_version=PROTOCOL_VERSION,
                  started_utc=datetime.now(timezone.utc).isoformat(),
                  python=sys.version, platform=platform.platform(),
                  machine=platform.machine(), machine_id=args.machine_id,
                  cpu=command('sysctl', '-n', 'machdep.cpu.brand_string') if sys.platform == 'darwin' else platform.processor(),
                  ram_bytes=command('sysctl', '-n', 'hw.memsize') if sys.platform == 'darwin' else None,
                  compiler=command(os.environ.get('CXX', 'c++'), '--version'),
                  build_config={key: sysconfig.get_config_var(key) for key in ('CC', 'CXX', 'CFLAGS')},
                  build_environment={key: os.environ.get(key) for key in ('CC', 'CXX', 'CFLAGS', 'CXXFLAGS', 'LDFLAGS')},
                  build_log=build_log,
                  build_log_sha256=hashlib.sha256(build_log.encode('utf-8')).hexdigest() if build_log is not None else None,
                  git_commit=command('git', 'rev-parse', 'HEAD', cwd=root),
                  git_status=command('git', 'status', '--porcelain', cwd=root),
                  label=args.label, versions=versions, imports=imports,
                  package_mode='installed' if args.installed_package else 'checkout',
                  package_artifact=artifact, package_hashes=hashes,
                  retained_size_version=RETAINED_SIZE_VERSION,
                  cjson5_extension=_core.__file__,
                  extension_sha256=hashlib.sha256(Path(_core.__file__).read_bytes()).hexdigest(),
                  harness_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                  count=args.count, repeat=args.repeat, warmup_calls=1,
                  memory_repeat=args.memory_repeat, target_ms=args.target_ms,
                  gc_enabled=True, seed=20261216,
                  semantics=semantics(args.libraries), results=[])
    jobs = selected_jobs(args.case or CASES, args.operation or OPERATIONS, args.libraries)
    samples = {job: [] for job in jobs}
    rng = random.Random(report['seed'])
    def run(job, measure):
        case, op, lib = job
        cmd = [sys.executable, str(Path(__file__).resolve()), '--child',
               '--case', case, '--operation', op, '--library', lib,
               '--count', str(args.count), '--target-ms', str(args.target_ms),
               '--measure', measure]
        sample = json.loads(subprocess.check_output(cmd, text=True, cwd=root))
        if lib == 'cjson5' and sample.pop('package_hashes') != hashes:
            raise RuntimeError('benchmark child imported different cjson5 files')
        return sample
    for index in range(args.repeat):
        order = jobs[:]
        rng.shuffle(order)
        for job in order:
            samples[job].append(run(job, 'timing'))
        print(f'timing round {index + 1}/{args.repeat} complete', flush=True)
    for job in jobs:
        values = samples[job]
        memory = [run(job, 'memory') for _ in range(args.memory_repeat)]
        seconds = [sample['seconds'] for sample in values]
        report['results'].append(dict(case=job[0], operation=job[1], library=job[2],
                                     samples=values, median_seconds=statistics.median(seconds),
                                     min_seconds=min(seconds), max_seconds=max(seconds),
                                     memory_samples=memory,
                                     median_retained_bytes=median_available(memory, 'retained_bytes'),
                                     median_peak_rss_bytes=median_available(memory, 'peak_rss_bytes'),
                                     median_additional_peak_bytes=median_available(memory, 'additional_peak_bytes')))
    report['finished_utc'] = datetime.now(timezone.utc).isoformat()
    report_rows(report)
    (args.output / 'results.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    write_summary(report, args.output / 'summary.csv')
    print(args.output / 'results.json')


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', type=Path, default=ROOT)
    parser.add_argument('--installed-package', action='store_true',
                        help='Measure a non-editable installed distribution instead of the checkout')
    parser.add_argument('--installation-report', type=Path,
                        help='pip --report file identifying the installed cjson5 wheel')
    parser.add_argument('--wheel', type=Path, help='Local wheel to verify against pip and the imported files')
    parser.add_argument('--output', type=Path)
    parser.add_argument('--count', type=int, default=100000)
    parser.add_argument('--repeat', type=int, default=5)
    parser.add_argument('--target-ms', type=float, default=50)
    parser.add_argument('--case', choices=CASES + ('singletons',), action='append')
    parser.add_argument('--child', action='store_true')
    parser.add_argument('--library', choices=LIBRARIES)
    parser.add_argument('--operation', choices=OPERATIONS, action='append')
    parser.add_argument('--measure', choices=('timing', 'memory'), default='timing')
    parser.add_argument('--libraries', choices=LIBRARIES, nargs='+', default=LIBRARIES)
    parser.add_argument('--memory-repeat', type=int, default=3, help='Independent RSS and result size probes; 0 skips both')
    parser.add_argument('--build-log', type=Path, help='Embed actual forced-build commands and flags')
    parser.add_argument('--machine-id', help='Stable local runner label; recommended for history')
    parser.add_argument('--label', help='Human-readable experiment label')
    parser.add_argument('--compare', nargs=2, type=Path, metavar=('BASELINE', 'CANDIDATE'))
    parser.add_argument('--comparison-output', type=Path, help='Save the comparison as JSON')
    parser.add_argument('--allow-context-change', action='store_true')
    parser.add_argument('--max-regression-percent', type=float, help='Optional cjson5-only comparison threshold')
    args = parser.parse_args(argv)
    if args.installation_report or args.wheel:
        if not args.installed_package or not args.installation_report or not args.wheel:
            parser.error('wheel identification requires --installed-package, --installation-report and --wheel together')
    if args.installed_package and (args.child or args.compare or args.build_log):
        parser.error('--installed-package cannot be combined with --child, --compare or --build-log')
    if (args.count < 1 or args.repeat < 1 or args.memory_repeat < 0 or
            not math.isfinite(args.target_ms) or args.target_ms <= 0):
        parser.error('count/repeat/target-ms must be positive and finite; memory-repeat must be nonnegative')
    if (args.max_regression_percent is not None and
            (not math.isfinite(args.max_regression_percent) or args.max_regression_percent < 0)):
        parser.error('max-regression-percent must be finite and nonnegative')
    if args.child:
        if (not args.case or len(args.case) != 1 or not args.operation or
                len(args.operation) != 1 or not args.library):
            parser.error('child requires one case, operation and library')
        args.case, args.operation = args.case[0], args.operation[0]
        sample = child(args)
        if args.library == 'cjson5':
            sample['package_hashes'] = package_hashes()
        print(json.dumps(sample))
        return 0
    try:
        if args.compare:
            if args.comparison_output and args.comparison_output.exists():
                raise ValueError('--comparison-output already exists; retain earlier comparisons')
            before, after = [json.loads(path.read_text(encoding='utf-8')) for path in args.compare]
            comparison = compare_reports(before, after, allow_context_change=args.allow_context_change,
                                         max_regression_percent=args.max_regression_percent)
            if args.comparison_output:
                args.comparison_output.write_text(json.dumps(comparison, indent=2) + '\n', encoding='utf-8')
            if comparison['context_changes']:
                print('Context changes (exploratory): ' + ', '.join(comparison['context_changes']))
            print('case operation library candidate/baseline change% retained_delta_bytes')
            for row in comparison['results']:
                if row['library'] == 'cjson5':
                    delta = row['retained_delta_bytes']
                    retained = 'n/a' if delta is None else f'{delta:+}'
                    print(f"{row['case']} {row['operation']} cjson5 {row['after_over_before']:.3f} {row['change_percent']:+.1f}% {retained}"
                          + (' OUTPUT CHANGED' if row['output_changed'] else ''))
            return 0 if comparison['passed'] else 1
        if args.allow_context_change or args.max_regression_percent is not None or args.comparison_output:
            parser.error('comparison options require --compare')
        if args.output is None:
            parser.error('--output is required')
        if 'cjson5' not in args.libraries:
            parser.error('--libraries must include cjson5')
        if (len(set(args.libraries)) != len(args.libraries) or
                (args.case and len(set(args.case)) != len(args.case)) or
                (args.operation and len(set(args.operation)) != len(args.operation))):
            parser.error('duplicate library/case/operation selections are not allowed')
        run_benchmarks(args)
        return 0
    except (OSError, RuntimeError, ValueError, KeyError, TypeError, AttributeError,
            ImportError, subprocess.CalledProcessError) as error:
        print(f'Benchmark failed: {error}', file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(main())
