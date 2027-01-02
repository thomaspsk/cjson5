"""Retry one initial CI attempt only for proven macOS runner acquisition failures.

Run from trusted default-branch code. Reads GitHub metadata through gh; never
downloads artifacts or executes source from the triggering run. Dry-run unless
--apply is supplied by the workflow_run controller.
"""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import time
from urllib.parse import quote


MAX_ATTEMPTS = 2
COOLDOWN_SECONDS = 60
ACQUISITION_FAILURE = 'The job was not acquired by Runner of type hosted even after multiple attempts'
WORKFLOWS = {
    '.github/workflows/ci.yml': ('CI', ''),
    '.github/workflows/wheels.yml': ('Build release distributions', 'ci / '),
}
# The aggregate failure is safe to rerun only with this reviewed CI graph and
# checker. Workflow-editing PRs and older, different release graphs stay manual.
PROTECTED_FILES = (
    '.github/workflows/ci.yml', '.github/workflows/verification.yml',
    '.github/workflows/distributions.yml', '.github/workflows/maintenance.yml',
    '.github/workflows/wheels.yml', '.github/workflows/ci-retry.yml',
    'tools/ci.py', 'tools/ci_retry.py',
)


class Ineligible(Exception):
    """An ordinary no-retry decision; the original CI result stays unchanged."""


def require(condition, reason):
    if not condition:
        raise Ineligible(reason)


def positive_id(value):
    return type(value) is int and value > 0


def sha(value):
    return isinstance(value, str) and re.fullmatch(r'[0-9a-f]{40}', value) is not None


class GitHub:
    def __init__(self, repository):
        if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9-]*/[A-Za-z0-9_][A-Za-z0-9_.-]*', repository):
            raise ValueError('Invalid repository')
        self.repository = repository

    def request(self, method, path):
        # No shell, redirects to payload URLs, token output or implicit retries.
        result = subprocess.run(
            ['gh', 'api', '--hostname', 'github.com', '--method', method,
             f'repos/{self.repository}' + ('/' + path if path else '')],
            check=True, capture_output=True, text=True, timeout=30)
        return json.loads(result.stdout) if result.stdout.strip() else None

    def get(self, path):
        return self.request('GET', path)

    def post(self, path):
        return self.request('POST', path)

    def pages(self, path, field=None):
        rows = []
        expected = None
        for page in range(1, 11):
            data = self.get(f'{path}?per_page=100&page={page}')
            batch = data[field] if field else data
            if not isinstance(batch, list):
                raise ValueError('Invalid API page')
            if field:
                total = data['total_count']
                if type(total) is not int or total < 0 or (expected is not None and total != expected):
                    raise ValueError('Inconsistent API page count')
                expected = total
            rows.extend(batch)
            if len(batch) < 100:
                if expected is not None and len(rows) != expected:
                    raise ValueError('Incomplete API job list')
                return rows
        raise ValueError('API pagination limit reached')


def current_source(api, run, repository):
    """Require a current same-repository PR, default-branch head or release tag."""
    repo_id, default = repository['id'], repository['default_branch']
    main_sha = api.get(f'branches/{quote(default, safe="")}')['commit']['sha']
    require(sha(main_sha), 'Unknown default-branch head')
    if run['event'] == 'pull_request':
        links = run.get('pull_requests')
        require(isinstance(links, list) and len(links) == 1, 'Ambiguous pull request')
        number = links[0].get('number')
        require(positive_id(number), 'Unknown pull request')
        pr = api.get(f'pulls/{number}')
        require(pr.get('state') == 'open' and pr.get('merged') is False,
                'Closed pull request')
        require(pr['head']['repo']['id'] == repo_id and pr['base']['repo']['id'] == repo_id,
                'Fork pull requests require manual recovery')
        require(pr['base']['ref'] == default and pr['head']['sha'] == run['head_sha']
                and pr['head']['ref'] == run['head_branch'], 'Superseded pull request')
        require(run['path'] == '.github/workflows/ci.yml', 'Unexpected PR workflow')
    elif run['head_branch'] == default:
        require(run['event'] in ('push', 'schedule', 'workflow_dispatch')
                and main_sha == run['head_sha'], 'Superseded default-branch run')
    else:
        tag = run['head_branch']
        require(run['path'] == '.github/workflows/wheels.yml'
                and run['event'] in ('push', 'workflow_dispatch')
                and re.fullmatch(r'v\d+\.\d+\.\d+(?:(?:a|b|rc)\d+)?', tag),
                'Unsupported ref or event')
        target = api.get(f'git/ref/tags/{quote(tag, safe="")}')['object']
        for _ in range(5):
            if target['type'] != 'tag':
                break
            require(sha(target['sha']), 'Invalid annotated tag')
            target = api.get(f'git/tags/{target["sha"]}')['object']
        require(target['type'] == 'commit' and target['sha'] == run['head_sha'],
                'Changed release tag')
        comparison = api.get(f'compare/{run["head_sha"]}...{main_sha}')
        require(comparison.get('status') in ('ahead', 'identical')
                and comparison['merge_base_commit']['sha'] == run['head_sha'],
                'Release commit is outside default-branch history')


def aggregate_failure(job, prefix):
    if job.get('name') != prefix + 'CI' or job.get('conclusion') != 'failure':
        return False
    if not positive_id(job.get('runner_id')) or not job.get('runner_name'):
        return False
    steps = job.get('steps')
    if not isinstance(steps, list) or not steps:
        return False
    # A failed checkout, setup or other command is not an aggregate-only failure.
    return (all(step.get('status') == 'completed' for step in steps)
            and [step.get('name') for step in steps if step.get('conclusion') == 'failure']
            == ['Require every selected check group to succeed']
            and all(step.get('conclusion') in ('success', 'skipped', 'failure') for step in steps))


def unassigned_macos(api, job, prefix):
    name = job.get('name', '').removeprefix(prefix)
    labels = {
        'distributions / Wheels / macos-15 / arm64': 'macos-15',
        'distributions / Wheels / macos-15-intel / x86_64': 'macos-15-intel',
        **{f'verification / CPython 3.{version} / macos-15-intel': 'macos-15-intel'
           for version in range(11, 16)},
    }
    if (name not in labels or job.get('name') != prefix + name
            or job.get('labels') != [labels[name]]
            or type(job.get('runner_id')) is not int or job['runner_id'] != 0
            or job.get('runner_name') != '' or job.get('steps') != []
            or job.get('conclusion') not in ('failure', 'cancelled')):
        return False
    annotations = api.pages(f'check-runs/{job["id"]}/annotations')
    # A capacity warning alone is insufficient: it can appear on successful jobs.
    return any(isinstance(item.get('message'), str)
               and item['message'].strip().removesuffix('.') == ACQUISITION_FAILURE
               for item in annotations)


def plan_retry(api, event, repository_name, trusted_sha):
    require(event.get('action') == 'completed', 'Not a completed-run event')
    trigger = event['workflow_run']
    require(positive_id(trigger.get('id')) and sha(trusted_sha), 'Invalid run identity')
    repository = api.get('')
    require(repository['full_name'] == repository_name
            and positive_id(repository['id']) and repository['id'] == event['repository']['id'],
            'Repository identity mismatch')
    run = api.get(f'actions/runs/{trigger["id"]}')
    require(positive_id(run.get('id')) and run['id'] == trigger['id'] and sha(run.get('head_sha'))
            and run['head_sha'] == trigger.get('head_sha'), 'Run identity mismatch')
    require(run.get('run_attempt') == 1 and type(run['run_attempt']) is int
            and trigger.get('run_attempt') == 1 and type(trigger['run_attempt']) is int
            and run['run_attempt'] < MAX_ATTEMPTS, 'Retry budget exhausted or stale event')
    require(run.get('status') == 'completed' and run.get('conclusion') == 'failure'
            and trigger.get('status') == 'completed' and trigger.get('conclusion') == 'failure',
            'Run did not complete with failure')
    identities = (event['repository']['id'], run['repository']['id'],
                  run['head_repository']['id'], trigger['head_repository']['id'])
    require(all(positive_id(value) and value == repository['id'] for value in identities),
            'Fork runs require manual recovery')
    require(run.get('path') in WORKFLOWS, 'Workflow is not retryable')
    expected_name, prefix = WORKFLOWS[run['path']]
    workflow = api.get(f'actions/workflows/{run["path"].rsplit("/", 1)[1]}')
    require(run.get('name') == expected_name and trigger.get('name') == expected_name
            and positive_id(workflow.get('id')) and positive_id(run.get('workflow_id'))
            and workflow.get('id') == run.get('workflow_id')
            and workflow.get('path') == run['path'] and workflow.get('state') == 'active',
            'Workflow identity mismatch or workflow disabled')
    current_source(api, run, repository)
    for path in PROTECTED_FILES:
        baseline = api.get(f'contents/{path}?ref={trusted_sha}')
        source = api.get(f'contents/{path}?ref={run["head_sha"]}')
        require(sha(baseline.get('sha')) and source.get('sha') == baseline['sha']
                and baseline.get('type') == source.get('type') == 'file',
                'CI graph or aggregate checker changed; manual recovery required')
    jobs = api.pages(f'actions/runs/{run["id"]}/attempts/1/jobs', 'jobs')
    require(jobs and len({job['id'] for job in jobs}) == len(jobs), 'Incomplete or duplicate jobs')
    candidates, gates = [], 0
    for job in jobs:
        require(positive_id(job.get('id')) and job.get('run_id') == run['id']
                and job.get('head_sha') == run['head_sha']
                and type(job.get('run_attempt')) is int and job['run_attempt'] == 1
                and job.get('status') == 'completed', 'Stale or incomplete job metadata')
        if job.get('conclusion') in ('success', 'skipped'):
            continue
        if aggregate_failure(job, prefix):
            gates += 1
        elif unassigned_macos(api, job, prefix):
            candidates.append(job['id'])
        else:
            raise Ineligible('A build, test, cancellation or unrecognized failure blocks automatic retry')
    require(candidates and gates == 1, 'No proven acquisition failure and failed aggregate gate')
    return {'run_id': run['id'], 'head_sha': run['head_sha'], 'job_ids': sorted(candidates)}


def evaluate(api, event, repository_name, trusted_sha, *, apply=False, pause=time.sleep):
    try:
        plan = plan_retry(api, event, repository_name, trusted_sha)
        if not apply:
            return dict(plan, retry_requested=False, reason='Eligible; dry-run only')
        pause(COOLDOWN_SECONDS)
        # Recheck the attempt budget, current PR/ref, complete jobs, annotations
        # and graph immediately before the single mutation. Never retry a POST.
        require(plan_retry(api, event, repository_name, trusted_sha) == plan,
                'Retry eligibility changed during cooldown')
        repository = api.get('')
        latest = api.get(f'actions/runs/{plan["run_id"]}')
        require(type(latest.get('run_attempt')) is int and latest['run_attempt'] == 1
                and latest.get('status') == 'completed' and latest.get('conclusion') == 'failure'
                and latest.get('head_sha') == plan['head_sha'], 'Run changed before retry request')
        # Head/ref checks come last, after the potentially longer graph/job reads.
        # GitHub offers no atomic current-head condition on the rerun endpoint.
        current_source(api, latest, repository)
        api.post(f'actions/runs/{plan["run_id"]}/rerun-failed-jobs')
        return dict(plan, retry_requested=True, reason='One acquisition-only retry requested')
    except Ineligible as error:
        return {'retry_requested': False, 'reason': str(error)}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply', action='store_true', help='Request the bounded retry')
    args = parser.parse_args(argv)
    try:
        event = json.loads(Path(os.environ['GITHUB_EVENT_PATH']).read_text(encoding='utf-8'))
        repository_name, trusted_sha = os.environ['GITHUB_REPOSITORY'], os.environ['GITHUB_SHA']
        if args.apply:
            require(os.environ.get('GITHUB_EVENT_NAME') == 'workflow_run'
                    and os.environ.get('GITHUB_REF') == 'refs/heads/' + event['repository']['default_branch'],
                    'Mutation requires the trusted default-branch workflow_run context')
        result = evaluate(GitHub(repository_name), event, repository_name, trusted_sha, apply=args.apply)
    except (KeyError, TypeError, ValueError, OSError, subprocess.SubprocessError, Ineligible):
        print('Retry evaluation failed; no further API requests will be made. Inspect the original CI run.')
        return 1
    output = json.dumps(result, sort_keys=True)
    print(output)
    if os.environ.get('GITHUB_STEP_SUMMARY'):
        with open(os.environ['GITHUB_STEP_SUMMARY'], 'a', encoding='utf-8') as summary:
            summary.write('```json\n' + output + '\n```\n')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
