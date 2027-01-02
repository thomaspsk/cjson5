"""The privileged controller must fail closed without replaying test failures."""
import contextlib
import copy
import io
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest import mock

from tools import ci_retry as retry


REPOSITORY = 'thomaspsk/cjson5'
BASE, HEAD, BLOB = 'a' * 40, 'b' * 40, 'c' * 40
REPO_ID, RUN_ID = 517451550, 71


class FakeGitHub:
    def __init__(self):
        self.repository = {'id': REPO_ID, 'full_name': REPOSITORY, 'default_branch': 'main'}
        self.run = {
            'id': RUN_ID, 'head_sha': HEAD, 'run_attempt': 1,
            'status': 'completed', 'conclusion': 'failure', 'name': 'CI',
            'path': '.github/workflows/ci.yml', 'workflow_id': 9,
            'repository': {'id': REPO_ID}, 'head_repository': {'id': REPO_ID},
            'head_branch': 'feature', 'event': 'pull_request',
            'pull_requests': [{'number': 42}],
        }
        self.pr = {'state': 'open', 'merged': False,
                   'head': {'sha': HEAD, 'ref': 'feature', 'repo': {'id': REPO_ID}},
                   'base': {'ref': 'main', 'repo': {'id': REPO_ID}}}
        self.main_sha = BASE
        self.tag_target = {'type': 'commit', 'sha': HEAD}
        self.comparison = {'status': 'ahead', 'merge_base_commit': {'sha': HEAD}}
        self.workflow_state = 'active'
        self.changed_files = set()
        self.jobs = [self.job(1, 'Linux test gate', 'success'),
                     self.job(2, 'distributions / Wheels / macos-15 / arm64', 'cancelled'),
                     self.job(3, 'CI', 'failure'),
                     self.job(4, 'distributions / collect', 'skipped')]
        self.jobs[1].update(labels=['macos-15'], runner_id=0, runner_name='', steps=[])
        self.jobs[2]['steps'] = [
            {'name': 'Run actions/checkout@pinned', 'status': 'completed', 'conclusion': 'success'},
            {'name': 'Require every selected check group to succeed',
             'status': 'completed', 'conclusion': 'failure'},
        ]
        self.annotations = {2: [{'message': retry.ACQUISITION_FAILURE}]}
        self.gets, self.posts = [], []

    @staticmethod
    def job(number, name, conclusion):
        return {'id': number, 'run_id': RUN_ID, 'head_sha': HEAD, 'run_attempt': 1,
                'status': 'completed', 'conclusion': conclusion, 'name': name,
                'runner_id': 100, 'runner_name': 'hosted', 'labels': ['ubuntu-24.04'],
                'steps': [{'name': 'Tests', 'status': 'completed', 'conclusion': 'success'}]}

    def event(self):
        return {'action': 'completed', 'repository': copy.deepcopy(self.repository),
                'workflow_run': copy.deepcopy(self.run)}

    def get(self, path):
        self.gets.append(path)
        if path == '':
            result = self.repository
        elif path == f'actions/runs/{RUN_ID}':
            result = self.run
        elif path.startswith('actions/workflows/'):
            result = {'id': 9, 'path': self.run['path'], 'state': self.workflow_state}
        elif path == 'branches/main':
            result = {'commit': {'sha': self.main_sha}}
        elif path == 'pulls/42':
            result = self.pr
        elif path.startswith('contents/'):
            source = path.split('?', 1)[0].removeprefix('contents/')
            changed = source in self.changed_files and path.endswith('ref=' + HEAD)
            result = {'type': 'file', 'sha': 'd' * 40 if changed else BLOB}
        elif path == 'git/ref/tags/v0.1.13':
            result = {'object': self.tag_target}
        elif path == f'git/tags/{BLOB}':
            result = {'object': {'type': 'commit', 'sha': HEAD}}
        elif path == f'compare/{HEAD}...{BASE}':
            result = self.comparison
        else:
            raise AssertionError('Unexpected API read: ' + path)
        return copy.deepcopy(result)

    def pages(self, path, field=None):
        self.gets.append(path)
        if path == f'actions/runs/{RUN_ID}/attempts/1/jobs':
            assert field == 'jobs'
            return copy.deepcopy(self.jobs)
        if path.startswith('check-runs/'):
            return copy.deepcopy(self.annotations.get(int(path.split('/')[1]), []))
        raise AssertionError('Unexpected API page: ' + path)

    def post(self, path):
        self.posts.append(path)
        self.run['run_attempt'] = 2
        self.run['status'] = 'queued'
        self.run['conclusion'] = None


class RetryPolicyTests(unittest.TestCase):
    def setUp(self):
        self.api = FakeGitHub()

    def evaluate(self, *, apply=False, pause=lambda seconds: None, event=None):
        return retry.evaluate(self.api, event or self.api.event(), REPOSITORY, BASE,
                              apply=apply, pause=pause)

    def assert_no_retry(self):
        result = self.evaluate(apply=True, pause=lambda seconds: self.fail('Unexpected cooldown'))
        self.assertFalse(result['retry_requested'])
        self.assertEqual([], self.api.posts)

    def test_one_retry_rechecks_after_cooldown_and_never_writes_a_check_status(self):
        event = self.api.event()
        pause = mock.Mock()
        result = self.evaluate(apply=True, pause=pause, event=event)
        pause.assert_called_once_with(60)
        self.assertTrue(result['retry_requested'])
        self.assertEqual([2], result['job_ids'])
        self.assertEqual([f'actions/runs/{RUN_ID}/rerun-failed-jobs'], self.api.posts)
        self.assertEqual(2, self.api.gets.count(f'actions/runs/{RUN_ID}/attempts/1/jobs'))
        self.assertFalse(self.evaluate(apply=True, event=event)['retry_requested'])
        self.assertEqual(1, len(self.api.posts))

    def test_dry_run_does_not_sleep_or_mutate(self):
        result = self.evaluate(pause=lambda seconds: self.fail('Dry-run slept'))
        self.assertEqual([2], result['job_ids'])
        self.assertFalse(result['retry_requested'])
        self.assertEqual([], self.api.posts)

    def test_multiple_proven_mac_failures_share_one_retry_budget(self):
        job = self.api.job(5, 'verification / CPython 3.15 / macos-15-intel', 'failure')
        job.update(labels=['macos-15-intel'], runner_id=0, runner_name='', steps=[])
        self.api.jobs.append(job)
        self.api.annotations[5] = [{'message': retry.ACQUISITION_FAILURE + '.'}]
        self.assertEqual([2, 5], self.evaluate(apply=True)['job_ids'])
        self.assertEqual(1, len(self.api.posts))

    def test_build_test_sanitizer_and_executed_cancellation_block_entire_retry(self):
        for name in ('Unit tests', 'Native sanitizer', 'Build wheel', 'CI'):
            for conclusion in ('failure', 'cancelled', 'timed_out', 'action_required'):
                with self.subTest(name=name, conclusion=conclusion):
                    self.api = FakeGitHub()
                    job = self.api.job(5, name, conclusion)
                    job['steps'][0]['conclusion'] = conclusion
                    self.api.jobs.append(job)
                    self.assert_no_retry()

    def test_only_the_reviewed_aggregate_check_failure_is_allowed(self):
        for value in ('Run test suite', 'Run actions/checkout@pinned', None):
            with self.subTest(value=value):
                self.api = FakeGitHub()
                self.api.jobs[2]['steps'][1]['name'] = value
                self.assert_no_retry()
        self.api = FakeGitHub()
        self.api.jobs[2]['steps'][0]['conclusion'] = 'failure'
        self.assert_no_retry()

    def test_no_runner_proof_must_be_complete(self):
        cases = {'runner_id': (1, None, False), 'runner_name': ('hosted', None),
                 'steps': (None, [{'name': 'Set up job'}]),
                 'labels': (['self-hosted', 'macos-15'], ['macos-26'], [], None),
                 'name': ('Publish wheels', 'distributions / Wheels / macos-15-intel / x86_64')}
        for field, values in cases.items():
            for value in values:
                with self.subTest(field=field, value=value):
                    self.api = FakeGitHub()
                    self.api.jobs[1][field] = value
                    self.assert_no_retry()

    def test_warning_only_substrings_missing_and_unknown_annotations_do_not_qualify(self):
        for messages in ([], [{'message': 'Due to capacity constraints, jobs may queue.'}],
                         [{'message': 'prefix ' + retry.ACQUISITION_FAILURE}],
                         [{'message': None}], [{'message': 'Internal server error'}]):
            with self.subTest(messages=messages):
                self.api = FakeGitHub()
                self.api.annotations[2] = messages
                self.assert_no_retry()

    def test_unknown_linux_failures_and_incomplete_job_lists_block_retry(self):
        for field, value in (('run_id', 99), ('head_sha', BASE), ('run_attempt', 2),
                             ('run_attempt', True), ('status', 'queued')):
            with self.subTest(field=field):
                self.api = FakeGitHub()
                self.api.jobs[1][field] = value
                self.assert_no_retry()
        self.api = FakeGitHub()
        self.api.jobs[1]['labels'] = ['ubuntu-24.04']
        self.assert_no_retry()
        clean = FakeGitHub().jobs
        for jobs in ([], [clean[1]], clean + [clean[1]]):
            self.api = FakeGitHub()
            self.api.jobs = jobs
            self.assert_no_retry()

    def test_success_manual_cancellation_later_attempts_and_stale_events_are_ineligible(self):
        for field, value in (('conclusion', 'success'), ('conclusion', 'cancelled'),
                             ('status', 'in_progress'), ('run_attempt', 2), ('run_attempt', True),
                             ('path', '.github/workflows/publish.yml')):
            with self.subTest(field=field, value=value):
                self.api = FakeGitHub()
                self.api.run[field] = value
                self.assert_no_retry()
        self.api = FakeGitHub()
        event = self.api.event()
        event['workflow_run']['head_sha'] = BASE
        self.assertFalse(self.evaluate(apply=True, event=event)['retry_requested'])
        self.assertEqual([], self.api.posts)

    def test_forks_closed_or_superseded_prs_and_workflow_editing_prs_stay_manual(self):
        mutations = (
            lambda api: api.run['head_repository'].update(id=123),
            lambda api: api.pr['head']['repo'].update(id=123),
            lambda api: api.pr.update(state='closed'),
            lambda api: api.pr.update(merged=True),
            lambda api: api.pr['head'].update(sha=BASE),
            lambda api: api.pr['base'].update(ref='other'),
            lambda api: api.run.update(pull_requests=[]),
            lambda api: setattr(api, 'workflow_state', 'disabled_manually'),
        )
        for mutate in mutations:
            self.api = FakeGitHub()
            mutate(self.api)
            self.assert_no_retry()
        for path in retry.PROTECTED_FILES:
            with self.subTest(path=path):
                self.api = FakeGitHub()
                self.api.changed_files.add(path)
                self.assert_no_retry()

    def test_new_commit_retry_or_failure_during_cooldown_cancels_request(self):
        for mutate in (lambda api: api.pr['head'].update(sha=BASE),
                       lambda api: api.run.update(run_attempt=2),
                       lambda api: api.jobs[0].update(conclusion='failure'),
                       lambda api: api.changed_files.add('tools/ci.py')):
            self.api = FakeGitHub()
            result = self.evaluate(apply=True, pause=lambda seconds: mutate(self.api))
            self.assertFalse(result['retry_requested'])
            self.assertEqual([], self.api.posts)

    def test_head_and_attempt_are_checked_after_the_second_complete_metadata_scan(self):
        for target in ('head', 'attempt'):
            self.api = FakeGitHub()
            original = self.api.get
            count = 0

            def get(path):
                nonlocal count
                watched = 'pulls/42' if target == 'head' else f'actions/runs/{RUN_ID}'
                if path == watched:
                    count += 1
                    if count == 3:
                        if target == 'head':
                            self.api.pr['head']['sha'] = BASE
                        else:
                            self.api.run['run_attempt'] = 2
                return original(path)

            self.api.get = get
            self.assertFalse(self.evaluate(apply=True)['retry_requested'])
            self.assertEqual([], self.api.posts)

    def test_current_main_runs_are_supported_but_old_main_runs_are_not(self):
        self.api.run.update(event='push', head_branch='main', pull_requests=[])
        self.api.main_sha = HEAD
        self.assertTrue(self.evaluate(apply=True)['retry_requested'])
        self.api = FakeGitHub()
        self.api.run.update(event='push', head_branch='main', pull_requests=[])
        self.assert_no_retry()

    def release_run(self):
        self.api.run.update(path='.github/workflows/wheels.yml', name='Build release distributions',
                            event='push', head_branch='v0.1.13', pull_requests=[])
        for job in self.api.jobs:
            job['name'] = 'ci / ' + job['name']

    def test_release_tags_must_be_unchanged_and_in_main_history(self):
        self.release_run()
        self.assertTrue(self.evaluate(apply=True)['retry_requested'])
        for change in ('tag', 'history'):
            self.api = FakeGitHub()
            self.release_run()
            if change == 'tag':
                self.api.tag_target['sha'] = BASE
            else:
                self.api.comparison['status'] = 'diverged'
            self.assert_no_retry()

    def test_annotated_release_tags_are_resolved_without_executing_source(self):
        self.release_run()
        self.api.tag_target = {'type': 'tag', 'sha': BLOB}
        self.assertTrue(self.evaluate(apply=True)['retry_requested'])

    def test_post_and_api_errors_are_not_retried(self):
        error = subprocess.CalledProcessError(1, ['gh', 'api'])
        self.api.post = mock.Mock(side_effect=error)
        with self.assertRaises(subprocess.CalledProcessError):
            self.evaluate(apply=True)
        self.api.post.assert_called_once()
        self.api = FakeGitHub()
        self.api.get = mock.Mock(side_effect=error)
        with self.assertRaises(subprocess.CalledProcessError):
            self.evaluate(apply=True)
        self.assertEqual([], self.api.posts)


class ClientAndWorkflowTests(unittest.TestCase):
    def test_all_job_pages_are_read_before_a_decision(self):
        api = retry.GitHub(REPOSITORY)
        api.get = mock.Mock(side_effect=[{'total_count': 101, 'jobs': list(range(100))},
                                         {'total_count': 101, 'jobs': [100]}])
        self.assertEqual(list(range(101)), api.pages('jobs', 'jobs'))
        self.assertEqual(2, api.get.call_count)
        api.get = mock.Mock(return_value={'total_count': 101, 'jobs': []})
        with self.assertRaises(ValueError):
            api.pages('jobs', 'jobs')
        api.get = mock.Mock(return_value=[{}] * 100)
        with self.assertRaises(ValueError):
            api.pages('annotations')
        self.assertEqual(10, api.get.call_count)

    def test_client_uses_only_github_api_with_no_shell_or_token_arguments(self):
        with mock.patch.object(retry.subprocess, 'run') as run:
            run.return_value.stdout = '{}'
            retry.GitHub(REPOSITORY).get('')
            command = run.call_args.args[0]
            self.assertEqual(['gh', 'api', '--hostname', 'github.com', '--method', 'GET',
                              'repos/' + REPOSITORY], command)
            self.assertNotIn('shell', run.call_args.kwargs)
            self.assertEqual(30, run.call_args.kwargs['timeout'])
        for repository in ('../../other', 'https://github.com/a/b', '-option/repo'):
            with self.assertRaises(ValueError):
                retry.GitHub(repository)

    def test_apply_refuses_a_pr_execution_context_before_any_api_call(self):
        with tempfile.TemporaryDirectory() as directory:
            event = Path(directory) / 'event.json'
            event.write_text(json.dumps(FakeGitHub().event()), encoding='utf-8')
            env = {'GITHUB_EVENT_PATH': str(event), 'GITHUB_REPOSITORY': REPOSITORY,
                   'GITHUB_SHA': BASE, 'GITHUB_EVENT_NAME': 'pull_request',
                   'GITHUB_REF': 'refs/pull/42/merge'}
            with mock.patch.dict(os.environ, env, clear=True), \
                    mock.patch.object(retry, 'GitHub') as api, contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(1, retry.main(['--apply']))
                api.assert_not_called()

    def test_controller_checkout_and_permissions_are_separate_from_builds(self):
        root = Path(retry.__file__).resolve().parents[1]
        workflow = (root / '.github/workflows/ci-retry.yml').read_text()
        self.assertIn('permissions: {}', workflow)
        self.assertIn('actions: write', workflow)
        self.assertIn('ref: ${{ github.sha }}', workflow)
        self.assertIn('sparse-checkout: tools/ci_retry.py', workflow)
        self.assertIn('persist-credentials: false', workflow)
        self.assertIn('python3 -I tools/ci_retry.py --apply', workflow)
        self.assertIn('github.event.workflow_run.run_attempt == 1', workflow)
        for forbidden in ('download-artifact', 'actions/cache', 'id-token:', 'checks: write',
                          'statuses: write', 'workflow_dispatch:', 'pull_request_target:',
                          'ref: ${{ github.event.workflow_run.head_sha }}'):
            self.assertNotIn(forbidden, workflow)
        for name in ('ci.yml', 'verification.yml', 'distributions.yml', 'maintenance.yml', 'wheels.yml'):
            self.assertNotIn('actions: write', (root / '.github/workflows' / name).read_text())
        gate = (root / '.github/workflows/ci.yml').read_text()
        self.assertIn('run: python3 -I tools/ci.py check', gate)


if __name__ == '__main__':
    unittest.main()
