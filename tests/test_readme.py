"""README version/table drift must fail without running optional benchmarks."""
import contextlib
import copy
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tools import update_readme


ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT / 'benchmarks/results/v0.1.4-2026-12-20.json'


class ReadmeTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.report = json.loads(ARCHIVE.read_text(encoding='utf-8'))
        for name in update_readme.input_hashes(ROOT):
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes((ROOT / name).read_bytes())
        self.set_version('0.1.4')
        # This is a test fixture; the archived measurement remains untouched.
        self.report['source_hashes'] = update_readme.input_hashes(self.root)
        self.name = 'benchmarks/results/measured.json'
        report_path = self.root / self.name
        report_path.parent.mkdir(parents=True)
        report_path.write_text(json.dumps(self.report), encoding='utf-8')
        self.readme = self.root / 'README.md'
        self.original = ('# Example\n\n' + update_readme.render(self.report, self.name, '0.1.4') +
                         '\n\n## Other documentation\nLeave this intact.\n')
        self.readme.write_text(self.original, encoding='utf-8')

    def set_version(self, version):
        (self.root / 'pyproject.toml').write_text(f'[project]\nversion = "{version}"\n', encoding='utf-8')

    def run_cli(self, *args):
        output = io.StringIO()
        with patch.object(update_readme, 'ROOT', self.root), contextlib.redirect_stdout(output), \
                contextlib.redirect_stderr(output):
            status = update_readme.main(list(args))
        return status, output.getvalue()

    def test_current_block_is_idempotent_and_check_does_not_write(self):
        self.assertEqual(self.original, update_readme.updated_readme(self.root))
        self.assertEqual(0, self.run_cli('--check')[0])
        self.assertEqual(self.original, self.readme.read_text(encoding='utf-8'))

    def test_version_bump_rejects_old_report_without_relabelling_it(self):
        self.set_version('0.1.5')
        status, output = self.run_cli('--check')
        self.assertEqual(1, status)
        self.assertIn('inputs changed', output)
        with self.assertRaisesRegex(ValueError, 'must measure project.version 0.1.5'):
            update_readme.render(self.report, self.name, '0.1.5')
        self.assertEqual('0.1.4', json.loads((self.root / self.name).read_text())['versions']['cjson5'])
        self.assertEqual(self.original, self.readme.read_text(encoding='utf-8'))

    def test_wrong_label_and_incomplete_protocol_fail(self):
        for field, value in (('label', 'v0.1.3'), ('repeat', 1), ('memory_repeat', 0), ('count', 20)):
            report = copy.deepcopy(self.report)
            report[field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                update_readme.render(report, self.name, '0.1.4')

    def test_partial_reference_suite_is_not_a_current_comparison(self):
        for missing in ('cjson5', 'meteorjson', 'json'):
            report = copy.deepcopy(self.report)
            report['results'] = [r for r in report['results'] if r['library'] != missing]
            with self.subTest(library=missing), self.assertRaisesRegex(ValueError, 'all eight libraries'):
                update_readme.render(report, self.name, '0.1.4')

    def test_changed_table_fails_and_regeneration_preserves_surrounding_text(self):
        changed = self.original.replace('| **cjson5 (0.1.4)** |', '| **cjson5 (0.1.3)** |')
        self.assertNotEqual(self.original, changed)
        self.readme.write_text(changed, encoding='utf-8')
        status, output = self.run_cli('--check')
        self.assertEqual(1, status)
        self.assertIn('benchmarks are stale', output)
        self.assertEqual(changed, self.readme.read_text(encoding='utf-8'))
        self.assertEqual(0, self.run_cli()[0])
        self.assertEqual(self.original, self.readme.read_text(encoding='utf-8'))

    def test_missing_duplicate_or_reversed_markers_fail(self):
        for changed in (self.original.replace(update_readme.BEGIN, ''),
                        update_readme.BEGIN + self.original,
                        self.original.replace(update_readme.BEGIN, update_readme.END, 1)):
            self.readme.write_text(changed, encoding='utf-8')
            with self.subTest(changed=changed[:50]), self.assertRaisesRegex(ValueError, 'exactly one ordered'):
                update_readme.updated_readme(self.root)

    def test_missing_or_escaping_report_fails_without_writing(self):
        for name in ('benchmarks/results/missing.json', '../outside.json', '/tmp/outside.json'):
            with self.subTest(name=name):
                self.assertEqual(1, self.run_cli('--report', name)[0])
                self.assertEqual(self.original, self.readme.read_text(encoding='utf-8'))

    def test_current_checkout_comparison_is_fresh(self):
        self.assertEqual((ROOT / 'README.md').read_text(encoding='utf-8'),
                         update_readme.updated_readme(ROOT))

    def test_changed_source_inputs_reject_stale_measurement(self):
        source = self.root / 'src/native/python.cpp'
        source.write_text(source.read_text(encoding='utf-8') + '\n// changed input\n', encoding='utf-8')
        status, output = self.run_cli('--check')
        self.assertEqual(1, status)
        self.assertIn('inputs changed', output)
        self.assertEqual(self.original, self.readme.read_text(encoding='utf-8'))

    def test_crlf_checkouts_preserve_measured_text_hashes(self):
        expected = update_readme.input_hashes(self.root)
        for name in expected:
            path = self.root / name
            path.write_bytes(path.read_bytes().replace(b'\r\n', b'\n').replace(b'\n', b'\r\n'))
        self.assertEqual(expected, update_readme.input_hashes(self.root))
        self.assertEqual(0, self.run_cli('--check')[0])
