"""Reproducible inputs/report comparisons, without optional packages or speed gates."""
import copy
import csv
import hashlib
import importlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
import zipfile
from unittest.mock import patch

from benchmarks import libraries


ROOT = Path(__file__).resolve().parents[1]
BASELINE = ROOT / 'benchmarks/results/library-baseline-2026-12-16/results.json'


class BenchmarkTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.baseline = json.loads(BASELINE.read_text(encoding='utf-8'))

    def test_frozen_corpus_and_original_runner_provenance(self):
        # Catch accidental corpus changes which could otherwise look like speedups.
        sources = {row['case']: row['samples'][0] for row in self.baseline['results']}
        for case, sample in sources.items():
            with self.subTest(case=case):
                source = libraries.source_for(case, libraries.workload(case, self.baseline['count']))
                self.assertEqual(sample['source_chars'], len(source))
                self.assertEqual(sample['source_bytes'], len(source.encode('utf-8')))
                self.assertEqual(sample['source_sha256'], hashlib.sha256(source.encode('utf-8')).hexdigest())
        archive = BASELINE.parent / 'harness.py'
        self.assertEqual(self.baseline['harness_sha256'], hashlib.sha256(archive.read_bytes()).hexdigest())

    def test_current_reference_versions_match_optional_pins(self):
        from tools import update_readme
        report_path, = update_readme.REPORT.findall((ROOT / 'README.md').read_text(encoding='utf-8'))
        current = json.loads((ROOT / report_path).read_text(encoding='utf-8'))
        pins = {}
        for line in (ROOT / 'requirements/benchmarks.txt').read_text(encoding='utf-8').splitlines():
            if line and not line.startswith('#'):
                name, version = line.split('==')
                pins[name] = version
        expected = {libraries.DISTRIBUTIONS[name]: version
                    for name, version in current['versions'].items()
                    if name not in ('cjson5', 'json')}
        self.assertEqual(expected, pins)

    def test_archived_reports_have_redacted_metadata(self):
        for path in (ROOT / 'benchmarks/results').rglob('*.json'):
            report = json.loads(path.read_text(encoding='utf-8'))
            if not isinstance(report, dict):  # Archived profiles are a list.
                continue
            with self.subTest(report=path.name):
                self.assertTrue(report['metadata_redacted'])
                self.assertIsNone(report.get('build_log'))
                if 'git_status' in report:
                    self.assertIn(report['git_status'], ('clean', 'dirty'))
                compiler = report.get('native_compiler') or report.get('compiler')
                self.assertNotIn('InstalledDir:', compiler or '')
                config_args = report.get('build_config', {}).get('CONFIG_ARGS')
                for value in [config_args, *report.get('build_environment', {}).values()]:
                    if value is not None:
                        self.assertRegex(value, r'^sha256:[a-f0-9]{64}$')
                paths = [report[key] for key in ('facade', 'extension', 'cjson5_extension')
                         if key in report]
                for name in [*paths, *report.get('imports', {}).values()]:
                    self.assertNotRegex(name, r'^(?:[/\\]|[A-Za-z]:|~)')

    def test_portable_selection_and_semantic_validation(self):
        jobs = libraries.selected_jobs(libraries.CASES, libraries.OPERATIONS, libraries.LIBRARIES)
        self.assertEqual(368, len(jobs))
        for case, op, lib in jobs:
            if case.startswith('json5_'):
                self.assertIn(lib, ('cjson5', 'pyjson5'))
                self.assertTrue(op.startswith('loads'))
        for name in ('cjson5', 'json'):
            lib = importlib.import_module(name)
            for case in libraries.CASES:
                value = libraries.workload(case, 20)
                source = libraries.source_for(case, value)
                operations = ('loads_str', 'loads_bytes') if case.startswith('json5_') else libraries.OPERATIONS
                if name == 'json' and case.startswith('json5_'):
                    continue
                for op in operations:
                    with self.subTest(library=name, case=case, operation=op):
                        result = libraries.operation_for(lib, op, value, source, source.encode('utf-8'))()
                        libraries.validate(result, value, op)
                        if op == 'dumps_bytes':
                            self.assertIsInstance(result, bytes)
                        elif op == 'dumps_text':
                            self.assertIsInstance(result, str)
        with self.assertRaises(AssertionError):
            libraries.validate({'wrong': 1}, {'right': 1}, 'loads_str')

    def test_installed_origin_rejects_editables_and_mixed_packages(self):
        libraries.package_origin(ROOT, False)
        with patch.object(libraries.importlib.metadata, 'distribution') as lookup:
            dist = lookup.return_value
            dist.locate_file.return_value = ROOT / 'src/cjson5'
            dist.read_text.return_value = '{}'
            libraries.package_origin(ROOT, True)
            dist.read_text.return_value = '{"dir_info":{"editable":true}}'
            with self.assertRaisesRegex(RuntimeError, 'non-editable'):
                libraries.package_origin(ROOT, True)
            dist.read_text.return_value = '{}'
            dist.locate_file.return_value = ROOT / 'other/cjson5'
            with self.assertRaisesRegex(RuntimeError, 'one non-editable'):
                libraries.package_origin(ROOT, True)

    def test_installation_report_checks_version_and_omits_private_url(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'install.json'
            record = dict(metadata=dict(name='cjson5', version='0.1.0rc3'),
                          download_info=dict(url='file:///private/wheels/cjson5-test.whl?token=secret',
                                             archive_info=dict(hashes=dict(sha256='a' * 64))))
            path.write_text(json.dumps(dict(install=[record])), encoding='utf-8')
            self.assertEqual(dict(filename='cjson5-test.whl', sha256='a' * 64),
                             libraries.installation_artifact(path, '0.1.0rc3'))
            with self.assertRaises(ValueError):
                libraries.installation_artifact(path, '0.1.0rc2')
            record['download_info']['url'] = 'file:///source.tar.gz'
            path.write_text(json.dumps(dict(install=[record])), encoding='utf-8')
            with self.assertRaises(ValueError):
                libraries.installation_artifact(path, '0.1.0rc3')

    def test_checkout_cannot_claim_a_wheel(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / 'run'
            for flags in (['--installation-report', 'report.json'],
                          ['--wheel', 'candidate.whl', '--installation-report', 'report.json'],
                          ['--installed-package', '--installation-report', 'report.json']):
                result = subprocess.run([sys.executable, str(ROOT / 'benchmarks/libraries.py'),
                                         '--output', str(output), *flags], capture_output=True)
                self.assertEqual(2, result.returncode)
                self.assertIn(b'wheel identification requires', result.stderr)
                self.assertFalse(output.exists())
        bad = dict(self.baseline, package_mode='checkout', package_artifact={'filename': 'bad.whl'})
        with self.assertRaisesRegex(ValueError, 'checkout'):
            libraries.report_rows(bad)

    def test_wheel_matches_both_report_and_loaded_modules(self):
        with tempfile.TemporaryDirectory() as directory:
            wheel = Path(directory) / 'cjson5-1.0-cp312-cp312-test.whl'
            modules = {'cjson5/__init__.py': b'facade', 'cjson5/_core.so': b'native'}
            with zipfile.ZipFile(wheel, 'w') as archive:
                for name, data in modules.items():
                    archive.writestr(name, data)
            artifact = dict(filename=wheel.name, sha256=hashlib.sha256(wheel.read_bytes()).hexdigest())
            hashes = {name: hashlib.sha256(data).hexdigest() for name, data in modules.items()}
            libraries.verify_wheel(wheel, artifact, '1.0', hashes)
            for bad in (dict(artifact, sha256='0' * 64), dict(artifact, filename='other.whl')):
                with self.assertRaisesRegex(ValueError, 'installation report'):
                    libraries.verify_wheel(wheel, bad, '1.0', hashes)
            for name in (*modules, 'cjson5/missing.py'):
                with self.assertRaisesRegex(ValueError, 'wheel'):
                    libraries.verify_wheel(wheel, artifact, '1.0', {**hashes, name: '0' * 64})

    def test_retained_size_counts_distinct_objects_and_shared_references(self):
        key = 'same string'
        child = [key, None]
        other = child.copy()
        result = {key: [child, child, other]}
        expected = sum(map(sys.getsizeof, (result, key, result[key], child, other, None)))
        self.assertEqual(expected, libraries.retained_bytes(result))
        for output in ('π😀', b'encoded'):
            self.assertEqual(sys.getsizeof(output), libraries.retained_bytes(output))
        chain = None
        for _ in range(2000):
            chain = [chain]
        self.assertEqual(2000 * sys.getsizeof([None]) + sys.getsizeof(None),
                         libraries.retained_bytes(chain))

    def test_result_traversal_follows_peak_capture_and_works_without_rss(self):
        args = SimpleNamespace(library='json', case='singletons', count=3,
                               operation='loads_bytes', measure='memory')
        measure = libraries.retained_bytes
        for readings in ((100, 120), (None, None)):
            with patch.object(libraries, 'peak_rss', side_effect=readings) as rss:
                def size(result):
                    self.assertEqual(2, rss.call_count)
                    return measure(result)
                with patch.object(libraries, 'retained_bytes', side_effect=size):
                    sample = libraries.child(args)
            self.assertEqual(readings[1], sample['peak_rss_bytes'])
            self.assertEqual(measure(json.loads('[[0],[0],[0]]')), sample['retained_bytes'])

    def test_retained_size_summary_and_historical_comparisons(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / 'run'
            cmd = [sys.executable, str(ROOT / 'benchmarks/libraries.py'), '--libraries', 'cjson5',
                   '--case', 'singletons', '--operation', 'loads_bytes', '--count', '10',
                   '--repeat', '1', '--memory-repeat', '1', '--target-ms', '1', '--output', str(output)]
            subprocess.run(cmd, check=True, capture_output=True)
            report = json.loads((output / 'results.json').read_text(encoding='utf-8'))
            row = report['results'][0]
            expected = sys.getsizeof([None] * 10) + 10 * sys.getsizeof([0]) + sys.getsizeof(0)
            self.assertEqual(expected, row['median_retained_bytes'])
            with (output / 'summary.csv').open(encoding='utf-8', newline='') as stream:
                self.assertEqual(expected, int(next(csv.DictReader(stream))['retained_bytes']))
            old = copy.deepcopy(report)
            old.pop('retained_size_version')
            old['results'][0].pop('median_retained_bytes')
            old['results'][0]['memory_samples'][0].pop('retained_bytes')
            comparison = libraries.compare_reports(old, report)['results'][0]
            self.assertIsNone(comparison['before_retained_bytes'])
            self.assertIsNone(comparison['retained_delta_bytes'])
            self.assertEqual(expected, comparison['after_retained_bytes'])
            larger = copy.deepcopy(report)
            row = larger['results'][0]
            row['median_retained_bytes'] += 100
            with self.assertRaisesRegex(ValueError, 'retained size median'):
                libraries.report_rows(larger)
            row['memory_samples'][0]['retained_bytes'] += 100
            change = libraries.compare_reports(larger, report)['results'][0]
            self.assertEqual(-100, change['retained_delta_bytes'])

    def test_comparison_tracks_cjson5_versions_and_regression_direction(self):
        changed = copy.deepcopy(self.baseline)
        changed['versions']['cjson5'] = '0.2.0'
        changed['git_commit'] = 'candidate'
        for row in changed['results']:
            factor = 0.8 if row['library'] == 'cjson5' else 2
            row['median_seconds'] *= factor
            for sample in row['samples']:
                sample['seconds'] *= factor
        result = libraries.compare_reports(self.baseline, changed, max_regression_percent=10)
        self.assertTrue(result['passed'])  # Reference regressions do not gate cjson5.
        first = result['results'][0]
        self.assertEqual('0.2.0', first['after_version'])
        self.assertAlmostEqual(0.8, first['after_over_before'])
        self.assertAlmostEqual(-20, first['change_percent'])
        self.assertFalse(libraries.compare_reports(changed, self.baseline, max_regression_percent=10)['passed'])

    def test_context_changes_and_reference_upgrades_need_explicit_opt_in(self):
        for key, value in (('python', 'different Python'), ('machine_id', 'other host'),
                           ('target_ms', 25), ('build_environment', {'CFLAGS': '-O0'}),
                           ('package_mode', 'installed')):
            candidate = copy.deepcopy(self.baseline)
            candidate[key] = value
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, 'incompatible context'):
                libraries.compare_reports(self.baseline, candidate)
            result = libraries.compare_reports(self.baseline, candidate, allow_context_change=True)
            self.assertIn(key, result['context_changes'])
        candidate = copy.deepcopy(self.baseline)
        candidate['versions']['meteorjson'] = '99.0'
        with self.assertRaisesRegex(ValueError, 'reference_versions'):
            libraries.compare_reports(self.baseline, candidate)

    def test_invalid_reports_and_changed_corpora_are_not_comparable(self):
        for mutation in ('source', 'selection', 'duplicate', 'incomplete', 'nonfinite', 'median', 'protocol'):
            candidate = copy.deepcopy(self.baseline)
            row = candidate['results'][0]
            if mutation == 'source':
                for sample in row['samples']:
                    sample['source_sha256'] = 'different'
            elif mutation == 'selection':
                candidate['results'].pop()
            elif mutation == 'duplicate':
                candidate['results'].append(copy.deepcopy(row))
            elif mutation == 'incomplete':
                row['samples'].pop()
            elif mutation == 'nonfinite':
                row['samples'][0]['seconds'] = float('nan')
            elif mutation == 'median':
                row['median_seconds'] *= 2
            else:
                candidate['protocol_version'] = 2
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                libraries.compare_reports(self.baseline, candidate, allow_context_change=True)

    def test_output_changes_are_visible_and_windows_memory_is_unavailable(self):
        candidate = copy.deepcopy(self.baseline)
        row = next(row for row in candidate['results'] if row['operation'] == 'dumps_bytes')
        for sample in row['samples']:
            sample['output_sha256'] = 'different-valid-output'
        result = libraries.compare_reports(self.baseline, candidate)
        self.assertTrue(any(row['output_changed'] for row in result['results']))
        with patch.dict(sys.modules, {'resource': None}):
            self.assertIsNone(libraries.peak_rss())
        self.assertIsNone(libraries.median_available([{'rss': None}], 'rss'))

    def test_malformed_cli_report_has_a_clear_failure_exit(self):
        with tempfile.TemporaryDirectory() as directory:
            report = Path(directory) / 'invalid.json'
            for invalid in ([], {'schema': 1, 'versions': {'cjson5': 'x'}, 'results': [None]}):
                report.write_text(json.dumps(invalid), encoding='utf-8')
                result = subprocess.run([sys.executable, str(ROOT / 'benchmarks/libraries.py'),
                                         '--compare', str(report), str(BASELINE)], capture_output=True)
                self.assertEqual(2, result.returncode)
                self.assertIn(b'Benchmark failed:', result.stderr)
                self.assertNotIn(b'Traceback', result.stderr)

    def test_unavailable_reference_does_not_skip_or_leave_a_report(self):
        actual_import = importlib.import_module
        def selected_import(name):
            if name == 'meteorjson':
                raise ModuleNotFoundError(name)
            return actual_import(name)
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / 'missing'
            with patch.object(libraries.importlib, 'import_module', side_effect=selected_import):
                self.assertEqual(2, libraries.main(['--libraries', 'cjson5', 'meteorjson', '--output', str(output)]))
            self.assertFalse(output.exists())

    def test_cli_smoke_has_versioned_artifacts_and_preserves_existing_results(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / 'run'
            cmd = [sys.executable, str(ROOT / 'benchmarks/libraries.py'), '--libraries', 'cjson5', 'json',
                   '--case', 'tiny', '--operation', 'loads_bytes', '--count', '10', '--repeat', '1',
                   '--memory-repeat', '0', '--target-ms', '1', '--output', str(output)]
            # Run outside the checkout to exercise explicit root/import handling.
            subprocess.run(cmd, cwd=directory, check=True, capture_output=True)
            report = json.loads((output / 'results.json').read_text(encoding='utf-8'))
            self.assertEqual({'cjson5', 'json'}, report['versions'].keys())
            self.assertEqual({'cjson5', 'json'}, report['semantics'].keys())
            self.assertEqual(2, len(report['results']))
            self.assertEqual(libraries.PROTOCOL_VERSION, report['protocol_version'])
            self.assertIsNone(report['results'][0]['median_peak_rss_bytes'])
            self.assertIsNone(report['results'][0]['median_retained_bytes'])
            self.assertEqual(libraries.package_hashes(), report['package_hashes'])
            self.assertIn('cjson5_version', (output / 'summary.csv').read_text(encoding='utf-8'))
            original = (output / 'results.json').read_bytes()
            failure = subprocess.run(cmd, cwd=directory, capture_output=True)
            self.assertNotEqual(0, failure.returncode)
            self.assertIn(b'new or empty directory', failure.stderr)
            self.assertEqual(original, (output / 'results.json').read_bytes())
            comparison = subprocess.run([sys.executable, str(ROOT / 'benchmarks/libraries.py'),
                                        '--compare', str(output / 'results.json'), str(output / 'results.json'),
                                        '--max-regression-percent', '0'], cwd=directory, capture_output=True)
            self.assertEqual(0, comparison.returncode, comparison.stderr)


if __name__ == '__main__':
    unittest.main()
