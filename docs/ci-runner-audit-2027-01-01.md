# macOS runner acquisition audit — 2027-01-01

The runner cancellation in PR #71 was a GitHub-hosted acquisition failure.
It was not a compiler, dependency, test or sanitizer failure. The job had
`runner_id=0`, no runner name and no steps. Its check annotations reported
failure to acquire a hosted runner and macOS arm64 capacity constraints.
The [targeted retry](https://github.com/thomaspsk/cjson5/actions/runs/53191238923/attempts/2)
passed without a source change.

## Observed evidence

Ten selected recent CI/release runs were inspected through the Actions jobs API
with `filter=all&per_page=100`. Eight contained Apple-silicon wheel jobs, with
nine actual attempts. The [retained JSON data](ci-runner-audit-2027-01-01-data.txt)
records their job IDs and timings. These runs include related PR, main and tag
builds, so they are not independent samples or a general failure-rate estimate.

Wait below is job creation to its first executed step, including matrix limits,
account scheduling and hosted-runner acquisition. It is not a measurement of
the hosting pool alone. For the unassigned cancellation, it is creation to
cancellation. Execution is first step to completion. Times are minutes:seconds.

| Run / attempt | Result | Wait | Execution |
| --- | --- | --- | --- |
| [53195925656 / 1](https://github.com/thomaspsk/cjson5/actions/runs/53195925656/job/164732758761) | success | 2:58 | 3:30 |
| [53191238923 / 1](https://github.com/thomaspsk/cjson5/actions/runs/53191238923/job/164717756001) | cancelled | 20:03 | No runner / no steps |
| [53191238923 / 2](https://github.com/thomaspsk/cjson5/actions/runs/53191238923/job/164726095433) | success | 10:05 | 3:26 |
| [53083399593 / 1](https://github.com/thomaspsk/cjson5/actions/runs/53083399593/job/164378431116) | success | 7:57 | 2:51 |
| [53083148310 / 1](https://github.com/thomaspsk/cjson5/actions/runs/53083148310/job/164377660758) | success | 3:31 | 3:26 |
| [53072477038 / 1](https://github.com/thomaspsk/cjson5/actions/runs/53072477038/job/164343220925) | success | 2:41 | 3:16 |
| [52843924548 / 1](https://github.com/thomaspsk/cjson5/actions/runs/52843924548/job/163584678608) | success | 7:53 | 2:52 |
| [52670828959 / 1](https://github.com/thomaspsk/cjson5/actions/runs/52670828959/job/163002040680) | success | 9:33 | 3:31 |
| [52428980394 / 1](https://github.com/thomaspsk/cjson5/actions/runs/52428980394/job/162183730244) | success | 2:57 | 3:13 |

The failed request waited 20:03 without executing. Its retry waited 10:05, then
completed all five arm64 wheel builds/tests in 3:26. The next main run acquired
the same runner label after 2:58 and finished the job in 3:30. Successful
attempts in this small sample took 2:51–3:31 to execute; acquisition/scheduling
was more variable.

GitHub may carry successful results into a later attempt with new job IDs and
creation timestamps but original step timestamps. Such retained results were
excluded when the first step predates the attempt's job creation. A retry must
not be counted as rerunning all successful jobs or produce negative queue times.

## Change and limits

The wheel matrix requests `macos-15 / arm64` and `macos-15-intel / x86_64`
first. GitHub documents [matrix creation order](https://docs.github.com/en/actions/how-tos/write-workflows/choose-what-workflows-do/run-job-variations)
and the [maximum parallel jobs](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax#jobsjob_idstrategymax-parallel)
setting. Listing scarce hosts first aims to avoid waiting behind the two Linux
builds; creation order does not guarantee dispatch order or an available host.
The native-arm64 host check runs before
cibuildwheel so a future routing mistake cannot silently replace native tests
with an Intel cross-build.

This preserves all 20 source-install combinations, five Python versions per
wheel platform, 25 wheels, sanitizer checks, artifact validation and the required
CI gate. The two-job wheel limit and four-job verification limit are unchanged.
A queued macOS request can still occupy a wheel slot and delay other targets.
There is no measured claim that reordering eliminates cancellations or improves
GitHub's capacity.

[GitHub documents](https://docs.github.com/en/actions/reference/runners/github-hosted-runners)
longer macOS start times under high demand. Its [account limits](https://docs.github.com/en/actions/reference/limits#job-concurrency-limits-for-github-hosted-runners)
also share a five-job macOS limit across standard/larger runners for Free, Pro
and Team plans. Four Intel verification jobs plus an Intel wheel build can use
five macOS slots; another concurrent release run adds demand. The API timestamps
alone do not identify which limit delayed a successful request. The targeted
retry's ten-minute wait, with the other jobs already complete, shows that
intra-run matrix contention is not the whole explanation.

## Alternatives considered

- Keep explicit OS pins. `macos-26` is a supported standard arm64 label, but
  [upstream reports](https://github.com/actions/runner-images/issues/15291)
  describe acquisition failures on both 15 and 26. An image migration changes
  the SDK/OS baseline without demonstrating independent capacity.
- Keep native Apple-silicon tests. [cibuildwheel explains](https://cibuildwheel.pypa.io/en/v4.1.1/platforms/#macos)
  that Intel hosts can cross-compile arm64 wheels but cannot execute their tests.
- Keep the matrix limits. Increasing parallelism adds demand and cannot create
  hosted capacity. Avoid overlapping a release-tag build with a still-running
  full main build when release timing permits.
- Larger hosted runners require a separate budget decision:
  [they are billed even for public repositories](https://docs.github.com/en/billing/concepts/product-billing/github-actions).
  They also share the account's macOS concurrency limit. No paid pool or
  self-hosted runner is enabled by this change.
- The initial mitigation kept recovery manual. The later
  [bounded acquisition-only controller](ci-retry.md) adds an isolated,
  metadata-only recovery exception; build tokens, fork approval and the
  required CI gate remain intact.

## Targeted recovery

The [automatic controller](ci-retry.md) may first use its one-attempt budget for
eligible same-repository runs. The procedure below remains available when
automatic eligibility is not met or the budget is exhausted.

1. Inspect the current approved commit, the failed job and its check annotations.
   Confirm no runner was assigned, no steps executed, and GitHub explicitly
   reported acquisition/capacity failure. Zero steps alone is insufficient:
   cancellation of a superseded PR must not trigger a retry.
2. Check [GitHub Status](https://www.githubstatus.com/) and current capacity
   evidence. An operational status page does not promise a free macOS runner.
   Once recovery looks reasonable, manually rerun the affected job and its
   dependants, retaining the successful results.
3. Wait for native wheel tests, artifact/manifest collection and the final
   required CI check to succeed for the intended commit. A cancellation or skip
   remains a failure until valid evidence replaces it.
4. If acquisition failures repeat, stop blind retries and give GitHub Support
   the run/job IDs, labels, UTC timestamps and annotations. Retain a visible
   blocker rather than bypassing Apple-silicon validation.

For an authorized maintainer, the CLI equivalents are below. Substitute the
current run/job IDs; these examples do not dispatch work automatically.

```sh
gh api "repos/thomaspsk/cjson5/actions/runs/RUN_ID/jobs?filter=all&per_page=100" --paginate
gh api repos/thomaspsk/cjson5/check-runs/JOB_ID/annotations
gh run rerun RUN_ID --repo thomaspsk/cjson5 --job JOB_ID
```

Compilation, dependency, assertion and sanitizer failures need diagnosis and
fixes. They are not eligible for this infrastructure recovery procedure.
