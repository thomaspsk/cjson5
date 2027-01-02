# Bounded macOS runner-acquisition recovery

[ci-retry.yml](../.github/workflows/ci-retry.yml) observes completed **CI** and
**Build release distributions** runs. It can request one automatic recovery
attempt, with a 60-second cooldown. The initial attempt plus this retry is the
entire automatic budget: `run_attempt` must still be 1. A manual retry also
consumes that budget. Publishing/index-install workflows are outside its scope.

## Eligibility

[tools/ci_retry.py](../tools/ci_retry.py) requires all of the following:

- The original run is completed with `failure`, belongs to this repository and
  is the first attempt of an active, allowlisted workflow. Whole-run manual
  cancellations and superseded-run cancellations are excluded.
- The source is a current open same-repository PR targeting the default branch,
  the current default-branch head, or an unchanged release tag whose commit is
  in default-branch history. Fork PRs stay under manual approval/recovery.
- The watched CI/reusable/controller workflow files and their policy helpers exactly match the
  reviewed default-branch snapshot used by the controller. CI-editing PRs and
  older, different CI graphs require manual recovery.
- Every non-aggregate failed/cancelled job is a known macOS verification or
  wheel job on the current pinned standard runner labels. It has `runner_id=0`,
  an empty runner name, zero steps and GitHub's explicit annotation that no
  hosted runner acquired it after multiple attempts. A capacity warning alone
  is insufficient; those warnings can also appear on successful jobs.
- The only executed failure is the original aggregate **CI** job's
  **Require every selected check group to succeed** command. A failed checkout,
  setup, compiler, test, sanitizer, timeout or other command blocks the entire
  automatic request, even if an acquisition failure also occurred.

The controller reads the complete attempt-specific job list and all annotation
pages with finite pagination limits. Missing, inconsistent or unknown data,
API errors and disabled workflows fail closed. It does not infer a service
failure from test logs or accept text supplied by a PR artifact.

## Retry and required CI result

After the cooldown, the controller repeats its eligibility checks and checks
the live attempt and current PR/ref again as its last reads. It then makes one
[re-run-failed-jobs request](https://docs.github.com/en/rest/actions/workflow-runs#re-run-failed-jobs-from-a-workflow-run).
This re-executes the proven acquisition failures and dependent jobs, including
artifact collection and the aggregate check. Successful jobs retain their
results. The request is never retried after an API error or uncertain response.

GitHub [reruns the original commit/ref with the original actor's privileges](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/re-run-workflows-and-jobs).
The controller does not write check/status conclusions or alter branch
protection. The original required **CI** check stays failed/pending until the
normal checker accepts every selected group's actual result. All 20 runtime
combinations, 25 native-tested wheels, sanitizers and artifact validation remain
configured. A second acquisition failure stays visible for manual recovery.

GitHub offers no atomic current-head precondition on the rerun API. A push can
race the final read and request, so an obsolete commit could still be rerun once
in that narrow window and interact with normal PR concurrency cancellation.
Strict current-head CI remains required for merging; an old commit's result
cannot satisfy the new commit's check.

## Permission boundary

GitHub's [workflow_run event](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#workflow_run)
uses a default-branch workflow and default-branch `github.sha`. The controller
checks out only its helper at that SHA, with credentials persistence disabled,
and invokes Python in isolated mode. It never checks out the triggering PR,
installs the package, restores its caches, or downloads/executes its artifacts.
The CI selector and aggregate checker also run Python in isolated mode so
repository modules cannot shadow their standard-library imports.

The controller's single job receives `actions: write` for the rerun API and
read-only `checks`, `contents` and `pull-requests` access. Its workflow default
permissions are empty. It has no publishing secrets, OIDC, status/check write
permission or approval calls. Build/test jobs retain read-only tokens; fork
approval settings and publication provenance remain unchanged. The only API
mutation implemented by the helper is the bounded rerun request. GitHub's
`actions: write` permission is broader than that endpoint, so trusted code,
checkout isolation and the absence of approval calls are essential boundaries.

Concurrency serializes duplicate controller events for one source run. The
live attempt budget is checked again before requesting work. The controller's
own name is not in its trigger list, and attempt 2 is ineligible, so failures
cannot form a retry loop. The controller job itself has a five-minute timeout.

## Verification and rollout

Run the offline policy and existing gate regressions with:

```sh
.venv/bin/python -m unittest discover -s tests -p 'test_ci*.py' -v
```

Tests include mixed acquisition/test failures, positive annotation proof,
multiple acquisition failures sharing one budget, duplicate/stale events,
cooldown changes, tags, forks, graph changes, pagination and API failures.
Maintenance CI runs these policy tests without making API requests.

The workflow becomes active only after it exists on the default branch; a PR
run cannot activate its proposed privileged controller. Passing policy tests
and workflow lint are not a claim that a real hosted acquisition failure was
observed and recovered. Record such live evidence separately when one occurs.
Disabling the controller workflow or reverting this change restores manual
recovery while leaving the required CI check and all coverage intact.
