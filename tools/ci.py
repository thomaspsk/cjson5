"""Select CI work from a complete Git diff and validate the required check.

Only explicitly recognized maintenance paths skip builds. Missing history,
unknown paths and events without a change range select the full suite.
"""
import argparse
import json
import os
from pathlib import Path, PurePosixPath
import re
import subprocess


GROUPS = ('verification', 'distributions')
WORKFLOWS = {
    '.github/workflows/verification.yml': {'verification'},
    '.github/workflows/distributions.yml': {'distributions'},
    '.github/workflows/wheels.yml': {'distributions'},
    '.github/workflows/maintenance.yml': set(),
    '.github/workflows/publish.yml': set(),
}
MAINTENANCE_FILES = {
    '.github/CODEOWNERS', '.github/dependabot.yml',
    'tools/ci.py', 'tests/test_ci.py',
    'requirements/benchmarks.txt', 'tests/test_benchmarks.py',
}


def select_groups(paths):
    groups = set()
    if not paths:
        return set(GROUPS)
    for path in paths:
        if path in WORKFLOWS:
            groups.update(WORKFLOWS[path])
        elif path == 'docs/UNICODE-LICENSE.txt':
            # This is wheel license metadata, not ordinary documentation.
            groups.add('distributions')
        elif path.startswith(('benchmarks/', 'docs/', '.agents/')):
            # These files do not compile into the library or wheels. Release
            # builds still validate the complete source archive and benchmarks.
            continue
        elif (PurePosixPath(path).suffix == '.md' and
              ('/' not in path or path.startswith('.github/'))):
            continue
        elif path in MAINTENANCE_FILES or path.startswith(
                '.github/ISSUE_TEMPLATE/'):
            continue
        else:
            # Includes build orchestration, library tests, packaging, licenses
            # and new files whose impact has not been classified.
            return set(GROUPS)
    return groups


def changed_paths(event_name, event, *, cwd=None):
    if event_name == 'pull_request':
        base = event['pull_request']['base']['sha']
        head = event['pull_request']['head']['sha']
        separator = '...'
    elif event_name == 'push' and event.get('ref') == 'refs/heads/main':
        base, head = event['before'], event['after']
        separator = '..'
    else:
        return None
    # Accept object IDs only, never revision expressions or command options.
    if any(not isinstance(sha, str) or not re.fullmatch(r'[0-9a-f]{40}', sha)
           or sha == '0' * 40 for sha in (base, head)):
        raise ValueError('Missing or invalid change range')
    result = subprocess.run(
        ['git', 'diff', '--name-only', '-z', '--no-renames', f'{base}{separator}{head}', '--'],
        cwd=cwd, check=True, capture_output=True)
    # Do not split on whitespace/newlines or truncate large changes. Disabling
    # rename detection includes both old and new paths in the classification.
    return [os.fsdecode(path) for path in result.stdout.split(b'\0') if path]


def plan(event_name, event, *, cwd=None):
    try:
        paths = changed_paths(event_name, event, cwd=cwd)
    except (KeyError, TypeError, ValueError, OSError, subprocess.CalledProcessError):
        return set(GROUPS), 'Change range unavailable; running the full suite.'
    if paths is None:
        return set(GROUPS), 'Scheduled, manual or release run; running the full suite.'
    groups = select_groups(paths)
    selected = ', '.join(sorted(groups)) or 'maintenance only'
    return groups, f'{len(paths)} changed paths; selected {selected}.'


def check_results(needs):
    errors = []
    for job in ('changes', 'maintenance'):
        if needs.get(job, {}).get('result') != 'success':
            errors.append(f'{job} must succeed')
    outputs = needs.get('changes', {}).get('outputs', {})
    expected_gate = 'success' if any(outputs.get(group) == 'true' for group in GROUPS) else 'skipped'
    gate_result = needs.get('preflight', {}).get('result')
    if gate_result != expected_gate:
        errors.append(f'preflight: result={gate_result!r}, expected={expected_gate!r}')
    for group in GROUPS:
        selected = outputs.get(group)
        result = needs.get(group, {}).get('result')
        expected = {'true': 'success', 'false': 'skipped'}.get(selected)
        if expected is None or result != expected:
            errors.append(f'{group}: selected={selected!r}, result={result!r}, expected={expected!r}')
    return errors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('plan', 'check'))
    args = parser.parse_args()
    if args.command == 'plan':
        event = json.loads(Path(os.environ['GITHUB_EVENT_PATH']).read_text(encoding='utf-8'))
        groups, reason = plan(os.environ['GITHUB_EVENT_NAME'], event)
        print(reason)
        with open(os.environ['GITHUB_OUTPUT'], 'a', encoding='utf-8') as output:
            for group in GROUPS:
                print(f'{group}={str(group in groups).lower()}', file=output)
        summary = reason
        result = 0
    else:
        needs = json.loads(os.environ['CI_NEEDS'])
        errors = check_results(needs)
        summary = json.dumps(needs, indent=2) + '\n' + ('\n'.join(errors) or 'All selected CI groups passed.')
        print(summary)
        result = int(bool(errors))
    with open(os.environ['GITHUB_STEP_SUMMARY'], 'a', encoding='utf-8') as output:
        print('```text\n' + summary + '\n```', file=output)
    return result


if __name__ == '__main__':
    raise SystemExit(main())
