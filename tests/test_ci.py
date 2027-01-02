"""CI routing must never turn missing evidence into a successful required check."""
import copy
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest

from tools import ci


class SelectionTests(unittest.TestCase):
    def test_documentation_and_repository_metadata(self):
        self.assertEqual(set(), ci.select_groups([
            'README.md', 'AGENTS.md', 'docs/api.md', '.agents/skills/example/SKILL.md',
            '.github/pull_request_template.md', '.github/ISSUE_TEMPLATE/bug_report.yml',
            '.github/CODEOWNERS', '.github/dependabot.yml']))

    def test_workflows_select_the_affected_group(self):
        cases = {
            'verification': {'verification'}, 'distributions': {'distributions'},
            'wheels': {'distributions'}, 'maintenance': set(), 'publish': set(),
            'ci': set(ci.GROUPS), 'new-workflow': set(ci.GROUPS),
        }
        for name, expected in cases.items():
            with self.subTest(name=name):
                self.assertEqual(expected, ci.select_groups([f'.github/workflows/{name}.yml']))
        self.assertEqual(set(ci.GROUPS), ci.select_groups([
            '.github/workflows/verification.yml', '.github/workflows/distributions.yml']))

    def test_benchmark_reports_and_documentation_only_need_maintenance(self):
        paths = ['README.md', 'docs/benchmarking.md', 'docs/performance.md',
                 'benchmarks/results/published-rc3-2026-12-18.json',
                 'benchmarks/results/published-rc4-2026-12-18.json',
                 'benchmarks/results/published-rc3-2026-12-18-singletons.json',
                 'benchmarks/results/published-rc4-2026-12-18-singletons.json',
                 'benchmarks/results/nested/storage.jsonl',
                 'benchmarks/results/nested/summary.csv',
                 'benchmarks/results/nested/profile.txt',
                 'benchmarks/results/nested/README.md']
        self.assertEqual(set(), ci.select_groups(paths))
        for path in paths:
            with self.subTest(path=path):
                self.assertEqual(set(), ci.select_groups([path]))

    def test_all_benchmark_files_only_need_maintenance(self):
        for path in ('benchmarks/libraries.py', 'benchmarks/storage.cpp',
                     'benchmarks/results/baseline/harness.py',
                     'benchmarks/results/probe.cpp', 'benchmarks/results/report.json.py',
                     'benchmarks/results/new-format', 'benchmarks/fixture.json',
                     'requirements/benchmarks.txt', 'tests/test_benchmarks.py'):
            with self.subTest(path=path):
                self.assertEqual(set(), ci.select_groups([path]))

    def test_documentation_assets_and_selector_checks_only_need_maintenance(self):
        self.assertEqual(set(), ci.select_groups([
            'docs/figure.svg', 'docs/example.json5', 'docs/notes.txt',
            '.agents/skills/example/template.json', 'tools/ci.py', 'tests/test_ci.py']))
        self.assertEqual({'distributions'}, ci.select_groups(['docs/UNICODE-LICENSE.txt']))

    def test_benchmark_changes_do_not_hide_build_changes(self):
        reports = ['README.md', 'benchmarks/results/run.json']
        for path in ('src/native/parser.cpp', 'pyproject.toml', 'tests/test_decoder.py',
                     'tools/verify.py', 'requirements/dev.txt', 'new-build-config'):
            with self.subTest(path=path):
                self.assertEqual(set(ci.GROUPS), ci.select_groups([*reports, path]))
        self.assertEqual({'verification'}, ci.select_groups([
            *reports, '.github/workflows/verification.yml']))
        self.assertEqual({'distributions'}, ci.select_groups([
            *reports, '.github/workflows/distributions.yml']))

    def test_build_inputs_unknown_paths_and_empty_diff_run_everything(self):
        for path in ('src/native/parser.cpp', 'src/cjson5/__init__.py', 'tests/test_async.py',
                     'requirements/dev.txt', 'requirements/build.txt', 'pyproject.toml',
                     'setup.py', 'MANIFEST.in', 'CMakeLists.txt', 'LICENSE',
                     'src/cjson5/packaged.md', 'new-build-config', 'README.md\nsetup.py'):
            with self.subTest(path=path):
                self.assertEqual(set(ci.GROUPS), ci.select_groups(['README.md', path]))
        self.assertEqual(set(ci.GROUPS), ci.select_groups([]))

    def test_manual_scheduled_release_and_unknown_events_run_everything(self):
        for event_name, event in [('workflow_dispatch', {}), ('schedule', {}),
                                 ('workflow_call', {}), ('new-event', {}),
                                 ('push', {'ref': 'refs/tags/v0.1.0'})]:
            with self.subTest(event_name=event_name, event=event):
                self.assertEqual(set(ci.GROUPS), ci.plan(event_name, event)[0])

    def test_missing_or_invalid_revisions_run_everything(self):
        for event in ({}, {'ref': 'refs/heads/main'},
                      {'ref': 'refs/heads/main', 'before': '0' * 40, 'after': 'a' * 40},
                      {'ref': 'refs/heads/main', 'before': '--bad-option', 'after': 'a' * 40}):
            self.assertEqual(set(ci.GROUPS), ci.plan('push', event)[0])
        self.assertEqual(set(ci.GROUPS), ci.plan('pull_request', {})[0])


class ChangeRangeTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.git('init', '-q', '-b', 'main')
        self.write('README.md', 'initial\n')
        self.write('src/native.cpp', 'initial\n')
        self.base = self.commit()

    def git(self, *args):
        return subprocess.check_output(['git', *args], cwd=self.root).decode().strip()

    def write(self, name, content):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding='utf-8')

    def commit(self):
        self.git('add', '.')
        self.git('-c', 'user.name=CI Test', '-c', 'user.email=ci@example.invalid',
                 'commit', '-qm', 'test fixture')
        return self.git('rev-parse', 'HEAD')

    def push(self, head):
        return {'ref': 'refs/heads/main', 'before': self.base, 'after': head}

    def test_push_covers_all_commits_and_more_than_300_paths(self):
        self.write('src/native.cpp', 'changed in first commit\n')
        self.commit()
        for index in range(305):
            self.write(f'docs/{index:04}.md', 'documentation\n')
        head = self.commit()
        paths = ci.changed_paths('push', self.push(head), cwd=self.root)
        self.assertEqual(306, len(paths))
        self.assertEqual(set(ci.GROUPS), ci.plan('push', self.push(head), cwd=self.root)[0])

    def test_pull_request_excludes_changes_only_on_base_branch(self):
        self.git('checkout', '-qb', 'feature')
        self.write('README.md', 'feature docs\n')
        head = self.commit()
        self.git('checkout', '-q', 'main')
        self.write('src/native.cpp', 'base-only code change\n')
        base = self.commit()
        event = {'pull_request': {'base': {'sha': base}, 'head': {'sha': head}}}
        self.assertEqual(['README.md'], ci.changed_paths('pull_request', event, cwd=self.root))
        self.assertEqual(set(), ci.plan('pull_request', event, cwd=self.root)[0])

    def test_renamed_code_into_docs_still_runs_builds(self):
        self.git('mv', 'src/native.cpp', 'example.md')
        head = self.commit()
        paths = ci.changed_paths('push', self.push(head), cwd=self.root)
        self.assertEqual({'src/native.cpp', 'example.md'}, set(paths))
        self.assertEqual(set(ci.GROUPS), ci.select_groups(paths))

    def test_report_addition_and_deletion_only_need_maintenance(self):
        self.write('benchmarks/results/run.json', '{}\n')
        head = self.commit()
        self.assertEqual(set(), ci.plan('push', self.push(head), cwd=self.root)[0])
        self.base = head
        self.git('rm', 'benchmarks/results/run.json')
        head = self.commit()
        self.assertEqual(set(), ci.plan('push', self.push(head), cwd=self.root)[0])

    def test_report_renames_to_or_from_library_code_run_builds(self):
        self.write('benchmarks/results/run.json', '{}\n')
        self.base = self.commit()
        self.git('mv', 'benchmarks/results/run.json', 'src/harness.py')
        head = self.commit()
        self.assertEqual(set(ci.GROUPS), ci.plan('push', self.push(head), cwd=self.root)[0])
        self.base = head
        self.git('mv', 'src/harness.py', 'benchmarks/results/run.json')
        head = self.commit()
        self.assertEqual(set(ci.GROUPS), ci.plan('push', self.push(head), cwd=self.root)[0])

    @unittest.skipIf(sys.platform == 'win32', 'Windows filenames cannot contain newlines')
    def test_filenames_are_nul_delimited(self):
        name = 'docs/with spaces\nand a newline.md'
        self.write(name, 'documentation\n')
        head = self.commit()
        self.assertEqual([name], ci.changed_paths('push', self.push(head), cwd=self.root))

    def test_unavailable_history_runs_everything(self):
        event = self.push('a' * 40)
        groups, reason = ci.plan('push', event, cwd=self.root)
        self.assertEqual(set(ci.GROUPS), groups)
        self.assertIn('unavailable', reason)


class WorkflowGateTests(unittest.TestCase):
    def setUp(self):
        workflow = Path(ci.__file__).resolve().parents[1] / '.github/workflows/ci.yml'
        # Inspect the job graph without adding a YAML dependency to maintenance
        # checks. actionlint validates the complete workflow syntax separately.
        parts = re.split(r'^  ([a-z][a-z-]*):\s*$', workflow.read_text(), flags=re.MULTILINE)
        self.jobs = dict(zip(parts[1::2], parts[2::2]))

    def dependencies(self, name):
        match = re.search(r'^    needs: (.+)$', self.jobs[name], flags=re.MULTILINE)
        self.assertIsNotNone(match, name)
        return {item.strip() for item in match[1].strip('[]').split(',')}

    def test_both_platform_groups_wait_for_tests_and_lint(self):
        for group in ci.GROUPS:
            with self.subTest(group=group):
                self.assertTrue({'changes', 'preflight', 'maintenance'} <= self.dependencies(group))
                # Keep the implicit success() guard; always() would bypass a
                # failed or skipped test/lint prerequisite.
                self.assertRegex(self.jobs[group],
                                 rf"(?m)^    if: needs.changes.outputs.{group} == 'true'$")

    def test_test_gate_runs_for_either_selected_group(self):
        gate = self.jobs['preflight']
        self.assertEqual({'changes'}, self.dependencies('preflight'))
        self.assertIn("if: needs.changes.outputs.verification == 'true' || "
                      "needs.changes.outputs.distributions == 'true'", gate)
        self.assertIn('run: python tools/verify.py\n', gate)
        self.assertNotIn('continue-on-error:', gate)
        self.assertNotIn('strategy:', gate)

    def test_required_check_observes_the_gate_even_after_failure(self):
        self.assertIn('preflight', self.dependencies('ci'))
        self.assertIn('if: ${{ always() }}', self.jobs['ci'])


class WheelSchedulingTests(unittest.TestCase):
    def setUp(self):
        workflow = Path(ci.__file__).resolve().parents[1] / '.github/workflows/distributions.yml'
        self.workflow = workflow.read_text(encoding='utf-8')
        self.hosts = re.findall(r'^          - \{os: ([^,]+), arch: ([^}]+)\}$',
                                self.workflow, flags=re.MULTILINE)

    def test_all_five_native_wheel_targets_remain_required(self):
        self.assertCountEqual([
            ('ubuntu-24.04', 'x86_64'), ('ubuntu-24.04-arm', 'aarch64'),
            ('macos-15', 'arm64'), ('macos-15-intel', 'x86_64'),
            ('windows-2025', 'AMD64'),
        ], self.hosts)
        self.assertNotIn('continue-on-error:', self.workflow)
        self.assertNotIn('CIBW_TEST_SKIP', self.workflow)

    def test_scarce_macos_hosts_are_listed_first(self):
        self.assertEqual([('macos-15', 'arm64'), ('macos-15-intel', 'x86_64')], self.hosts[:2])
        self.assertIn('max-parallel: 2', self.workflow)
        self.assertIn('fail-fast: false', self.workflow)

    def test_apple_silicon_host_is_checked_before_wheel_builds(self):
        guard = self.workflow.index('- name: Require native Apple-silicon wheel tests')
        build = self.workflow.index('- name: Build, repair and test wheels from the sdist')
        self.assertLess(guard, build)
        self.assertIn("if: matrix.arch == 'arm64'", self.workflow[guard:build])
        self.assertIn('run: test "$(uname -m)" = arm64', self.workflow[guard:build])


class RequiredCheckTests(unittest.TestCase):
    def needs(self, selected):
        return {
            'changes': {'result': 'success', 'outputs': {
                group: str(group in selected).lower() for group in ci.GROUPS}},
            'maintenance': {'result': 'success'},
            'preflight': {'result': 'success' if selected else 'skipped'},
            **{group: {'result': 'success' if group in selected else 'skipped'}
               for group in ci.GROUPS},
        }

    def test_only_intentional_skips_are_accepted(self):
        for selected in (set(), {'verification'}, {'distributions'}, set(ci.GROUPS)):
            needs = self.needs(selected)
            self.assertEqual([], ci.check_results(needs))
            for group in ci.GROUPS:
                for result in ('failure', 'cancelled', 'abandoned', '',
                               'skipped' if group in selected else 'success'):
                    with self.subTest(selected=selected, group=group, result=result):
                        invalid = copy.deepcopy(needs)
                        invalid[group]['result'] = result
                        self.assertTrue(ci.check_results(invalid))

    def test_failed_cancelled_skipped_or_missing_gate_cannot_pass(self):
        for selected in (set(), {'verification'}, {'distributions'}, set(ci.GROUPS)):
            for result in ('failure', 'cancelled', 'abandoned', '',
                           'skipped' if selected else 'success', None):
                with self.subTest(selected=selected, result=result):
                    needs = self.needs(selected)
                    if result is None:
                        del needs['preflight']
                    else:
                        needs['preflight']['result'] = result
                    self.assertTrue(any('preflight' in error for error in ci.check_results(needs)))

    def test_gate_failure_with_skipped_platform_jobs_fails_required_check(self):
        needs = self.needs(set(ci.GROUPS))
        needs['preflight']['result'] = 'failure'
        for group in ci.GROUPS:
            needs[group]['result'] = 'skipped'
        errors = ci.check_results(needs)
        self.assertTrue(any('preflight' in error for error in errors))
        for group in ci.GROUPS:
            self.assertTrue(any(group in error for error in errors))

    def test_missing_failed_or_cancelled_selection_and_maintenance_are_rejected(self):
        for group in ('changes', 'maintenance'):
            for result in ('failure', 'cancelled', 'skipped', 'abandoned', ''):
                needs = self.needs(set())
                needs[group]['result'] = result
                self.assertTrue(ci.check_results(needs))
        self.assertTrue(ci.check_results({}))
        for output in ('', 'TRUE', None, True):
            needs = self.needs(set())
            needs['changes']['outputs']['verification'] = output
            self.assertTrue(ci.check_results(needs))

    def test_command_emits_outputs_and_rejects_a_failed_required_job(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            event = root / 'event.json'
            event.write_text('{}', encoding='utf-8')
            output, summary = root / 'output', root / 'summary'
            env = dict(os.environ, GITHUB_EVENT_PATH=str(event),
                       GITHUB_EVENT_NAME='workflow_dispatch', GITHUB_OUTPUT=str(output),
                       GITHUB_STEP_SUMMARY=str(summary))
            script = str(Path(ci.__file__).resolve())
            subprocess.run([sys.executable, script, 'plan'], env=env, check=True,
                           capture_output=True)
            self.assertEqual('verification=true\ndistributions=true\n', output.read_text())
            needs = self.needs(set())
            needs['maintenance']['result'] = 'failure'
            env['CI_NEEDS'] = json.dumps(needs)
            result = subprocess.run([sys.executable, script, 'check'], env=env,
                                    capture_output=True, text=True)
            self.assertEqual(1, result.returncode)
            self.assertIn('maintenance must succeed', summary.read_text())
