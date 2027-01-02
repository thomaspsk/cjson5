# Local and CI verification

Local development uses GIL-enabled CPython 3.15.3, pinned in
[.python-version](../.python-version). The checker and CI target CPython
3.11–3.15. Local verification on 3.15 does not establish support on other hosts;
the expanded remote matrix and portable-wheel builds require their own results.

Use a C++14 compiler, CMake 3.22+ and Git. Windows
needs the MSVC C++ build tools; macOS needs Xcode command-line tools; Linux needs
C++/Python development headers. The lock pins Python development dependencies,
not the host compiler/SDK; this is not a byte-for-byte reproducible build claim.

## Setup

From the repository root:

```sh
pyenv install --skip-existing
python3 -m venv .venv
.venv/bin/python -m pip install --require-hashes -r requirements/dev.txt
.venv/bin/python tools/verify.py
```

The pyenv command installs the pinned interpreter using current python-build
definitions. The project pin selects it in this checkout without changing the
global Python version. With another Python manager, install CPython 3.15.3 and
use that interpreter to create `.venv`. Recreate an existing virtual environment
when changing Python versions; keep the old environment until the new one passes
verification.

On Windows replace `.venv/bin/python` with `.venv\Scripts\python.exe` and use
`python` to create the environment. `uv` is optional; pip is sufficient to run
the committed lock. `requirements/dev.txt` is the development environment
contract. The optional `release` dependency group selects release tools but does
not replace the verification lock.

Setup downloads the hashed dependencies. The checker rebuilds the editable
extension without build isolation, prints and checks both checkout import paths,
runs root unittest discovery and a deterministic benchmark smoke workload,
builds/tests the independent native core, builds an sdist and a wheel from that
sdist, checks archive contents and metadata, and runs fresh wheel/source install
tests outside the checkout. It finishes with `git diff --check`. No timing
threshold or performance claim follows from the benchmark smoke run.

Fresh source installation may download the exact backend versions in
[requirements/build.txt](../requirements/build.txt); the checker passes those
constraints to nested pip processes using `PIP_BUILD_CONSTRAINT` and, for older
bundled pip versions, `PIP_CONSTRAINT`. The dedicated build constraint is set only
for fresh distribution installations: pip rejects it with the editable install's
`--no-build-isolation`, including when inherited from the caller's environment.
Tests use local generated/committed data and
need no service accounts. This workflow does not claim a fully offline bootstrap.
It stops on the first failed command and returns nonzero. Missing tools,
dependency/index failures and compilation failures are blockers, not test passes.

Artifacts and native builds use a fresh temporary directory, cleaned on exit.
To keep distributions, use `python tools/verify.py --output-dir PATH` with a new
or empty directory. Existing artifacts are never deleted. Editable installation
updates only the active Python environment and the checkout's generated build
files; run in a virtual environment. Do not run two builds in one checkout at once.

[ci.yml](../.github/workflows/ci.yml) is the single CI entry point for PRs, pushes
to `main`, weekly checks and manual runs. When either build group is selected,
a single Ubuntu 24.04 / CPython 3.12 **Linux test gate** runs the complete shared
verifier, including root unittest discovery, native tests and fresh distribution
installs. Repository maintenance runs in parallel with selection and the test
gate. Both the test gate and maintenance (including actionlint and Markdown
checks) must succeed before either platform group starts. A failure, cancellation
or unexpected skip prevents platform jobs from starting and fails the final
required check. Lint coverage remains workflow and documentation checks.

CI calls reusable workflows for:

- [Library verification](../.github/workflows/verification.yml): the same shared
  command across the existing runtime/OS matrix, plus native/binding sanitizers.
- [Repository maintenance](../.github/workflows/maintenance.yml): Markdown links
  and workflow validation.
- [Distribution builds](../.github/workflows/distributions.yml): the source
  archive, all 25 portable wheels and complete artifact/manifest validation.

The early Linux run supplements the complete platform matrices and sanitizer
checks; it does not replace their platform-specific evidence. It uses the same
hashed development requirements and has a 20-minute timeout, without uploading
preview artifacts.

Source-install verification runs CPython 3.11–3.15 on Linux x86-64/arm64,
macOS Intel and Windows x64. Standard Intel macOS runners keep this matrix
moving when the hosted arm64 pool cannot acquire a runner. Apple-silicon
coverage remains in all five Python versions of the portable-wheel matrix and
the TestPyPI/PyPI architecture suites. The 20 source-install combinations,
25 wheels, sanitizer jobs, four-job verification limit and required CI gate are
unchanged. This routing change follows the documented unassigned-runner
cancellations during 0.1.11 preparation; it does not waive those checks.

### Change selection

The entry workflow always runs, so branch protection receives its required
**CI** check even for documentation-only PRs and merges. The
[selector](../tools/ci.py) uses the complete Git change range, with full history:
PR merge-base to PR head, or the push's previous commit to its new commit on
`main`. It includes deletions and both sides of renames, without a file-count
limit. The default for unknown paths, unavailable history or an empty diff is
the full suite.

| Change | Checks selected (in addition to maintenance) |
| --- | --- |
| Root Markdown, documentation and assets under `docs/` or `.agents/`, Markdown under `.github/`, issue templates, CODEOWNERS or Dependabot configuration | None |
| All files under `benchmarks/`, `requirements/benchmarks.txt` or `tests/test_benchmarks.py` | None |
| Selector `tools/ci.py` or its tests `tests/test_ci.py` | None; maintenance runs the selector and required-check tests. |
| `docs/UNICODE-LICENSE.txt` | Distribution builds; this is wheel license metadata. |
| `maintenance.yml` or `publish.yml` | None; publishing remains a separate manual operation. |
| `verification.yml` | Library verification and sanitizers |
| `distributions.yml` or `wheels.yml` | Source and portable-wheel builds, including manifest validation |
| `ci.yml`, library code/tests, packaging, build requirements, other licenses or unclassified paths | Both groups |
| Weekly, manual and release-tag builds | Both groups, regardless of changed paths |

Mixed changes take the union of their selected checks. The Linux test gate runs
when verification, distributions or both are selected, including a
distribution-only change. It is skipped for maintenance-only changes.
Maintenance always checks Markdown links, actionlint and the
selector/required-check regression tests.
Changes to build/test workflows exercise their affected jobs even when the
library source is unchanged. This policy skips rebuilding preview artifacts for
documentation and benchmark changes even though those files are included in
the sdist. Benchmark scripts, archived harnesses and the optional native storage
tool do not compile into the installed library or wheels. Changes to these
files use maintenance checks, including when combined with selector changes.
Release builds always run the complete suite and validate fresh artifacts from
the release commit. Ordinary documentation skips builds, while the Unicode
license notice keeps distribution validation because it is included in wheels.

External fork runs require maintainer approval under the
[CI trust policy](workflow.md#ci-trust-and-resource-policy), including for returning
contributors. Run each selected group's complete matrix after approval. Superseded PR runs are
cancelled; verification and wheel matrices allow four and two concurrent jobs
per run, respectively. Verification/sanitizers time out after 20 minutes, wheel
jobs after 30, and supporting jobs after 5–15. PR artifacts and verification
artifacts expire after seven days; non-PR distribution bundles remain available
for 90 days. These YAML limits reduce waste but cannot enforce trust against a
PR that changes them; the repository's external-contributor approval setting
provides that boundary.

The final job is named **CI**. It runs after selection, the test gate and all
three groups, including when a prerequisite fails. Selection and maintenance must succeed;
the test gate must succeed when either build group is selected and must be
skipped otherwise. Each selected build group must succeed and each excluded
group must be skipped.
An unexpected skip, missing selection output, failure, cancellation or abandoned
selected job fails the check. Selection and results appear in the run summary. In
branch protection, select the **CI** status check from GitHub Actions; individual
matrix job names do not need to be configured as required checks. Do not filter
the entry workflow by changed paths, which could leave the required check absent.

The tag/manual [release-build entry point](../.github/workflows/wheels.yml) calls
the same complete CI workflow. Publishing stays in its separate manual workflow;
ordinary CI artifacts are not accepted as release-build provenance. A failed
workflow cannot be published even if a distribution artifact was uploaded before
another group failed.

A local pass demonstrates only the host tested. Check the actual PR head's
aggregate CI result before claiming CI green. No Python/platform support is
added by this workflow.

### Reliability and failure diagnosis

Runner labels pin OS generations to Ubuntu 24.04 (x86/arm), macOS 15 (arm/Intel)
and Windows 2025, including publication smoke checks. This prevents an automatic
`-latest` migration from changing the compiler/SDK baseline. Hosted images still
receive updates; these labels do not freeze toolchains or guarantee capacity.
Verification and distribution support jobs cache pip downloads against both
committed requirement files. Dependency installation still runs with hashes;
environments, extensions and release artifacts are rebuilt rather than restored
from cache.

The failure audit for this change found unassigned `macos-latest` jobs in runs
[49686291253](https://github.com/thomaspsk/cjson5/actions/runs/49686291253),
[49682997773](https://github.com/thomaspsk/cjson5/actions/runs/49682997773) and
[49633625367](https://github.com/thomaspsk/cjson5/actions/runs/49633625367).
GitHub's annotation on job 153048335546 reported that no hosted runner acquired
the job after multiple attempts and cited macOS arm64 capacity constraints.
These are infrastructure failures, not passing tests. Selective runs reduce
unnecessary demand; OS pins reduce image drift, but neither eliminates hosted
capacity incidents. Keep the full runtime/architecture coverage for build changes.

The [2027-01-01 runner audit](ci-runner-audit-2027-01-01.md) separates
runner acquisition from execution using job/attempt metadata. Wheel builds
request macOS arm64 and Intel first under the existing two-job matrix limit,
to avoid placing their requests behind Linux builds. Matrix creation order
does not guarantee dispatch order or GitHub capacity. The arm64 job checks
the host architecture before cibuildwheel builds and tests all five Python
wheels natively. All 20 source-install combinations, 25 wheels and required
checks remain in place.

For an incomplete run, inspect the failed job and its annotations before changing
timeouts or code. A job with no runner assignment/steps needs a GitHub capacity
check. The [bounded acquisition-only controller](ci-retry.md) can make one
automatic retry after a 60-second cooldown for eligible same-repository runs.
It requires positive GitHub acquisition evidence and rejects any actual
build/test failure. Forks, CI-editing PRs and exhausted budgets remain manual;
use the
[recovery procedure](ci-runner-audit-2027-01-01.md#targeted-recovery) to retain
successful jobs. Increasing a
job's execution timeout cannot repair runner acquisition. Compilation, dependency,
semantic and sanitizer failures require diagnosis and fixes. Do not retry tests
automatically or accept abandoned jobs as success. Existing matrix limits,
timeouts and cancellation of superseded PR runs remain in place.

The retry controller has a separate metadata-only permission boundary and does
not replace or relax the required **CI** check. See its [eligibility and security
contract](ci-retry.md) for the one-attempt bound, trusted checkout and race limits.

## Repository maintenance checks

[maintenance.yml](../.github/workflows/maintenance.yml) is called by CI and checks
Markdown file/fragment links with Lychee 0.25.0 and workflows with actionlint 1.7.12. Actions use full commit
SHAs with readable version comments. The actionlint download is checked against
its committed SHA-256 before execution.

With those tools installed, run from the repository root:

```sh
lychee --offline --include-fragments --no-progress --remap "https://github\.com/thomaspsk/cjson5/blob/main/(.*) file://$PWD/\$1" './*.md' './docs/**/*.md' './.agents/**/*.md' './.github/**/*.md'
actionlint -color
git diff --check
```

The link check maps this repository's `blob/main` URLs to checkout files, so
README links are checked against the PR's content. Other external URLs are
excluded by offline mode and still need review when changed. Code examples are
not interpreted as links. These tools are development checks, not dependencies
of an installed cjson5 library.

Maintenance CI and the shared verifier also run
`python tools/update_readme.py --check`. This checks the current README comparison
against `project.version`, its retained full-suite report and measured input
hashes, without installing references or rerunning timing benchmarks. After a
version/performance change, follow
[benchmark preparation](benchmarking.md#benchmark-the-upcoming-release), retain
the newly measured report, and regenerate with
`python tools/update_readme.py --report benchmarks/results/REPORT.json`.
Do not relabel an old report or hand-edit the generated table. The focused
regressions run with `python -m unittest discover -s tests -p test_readme.py -v`.

## Additional checks by change

| Change | Required evidence |
| --- | --- |
| Markdown only | Run the repository link check above and review consistency; `git diff --check`. |
| GitHub workflows | Run actionlint and review permissions, full-SHA pins and actual CI results. |
| Python/API or verification tools | Shared checker; meaningful acceptance/failure tests. |
| Native bounds, ownership, exceptions or parser behavior | Shared checker plus native and binding ASan/UBSan below. |
| Async | Include responsiveness, cancellation, hook thread/context and concurrent-call tests already in root discovery; native lifetime changes also need sanitizers. |
| Packaging/release | Shared checker plus actual portable-wheel CI; follow [releasing](releasing.md) for publication. |
| Performance | [Reproducible benchmarks](performance.md), [cross-library tracking](benchmarking.md), raw measurements and limits, with no ordinary unit-test timing thresholds. |

Native sanitizer smoke checks on macOS/Linux with Clang:

```sh
clang++ -std=c++14 -Wall -Wextra -Werror -O1 -g -fsanitize=address,undefined -fno-omit-frame-pointer -Isrc/native src/native/parser.cpp src/native/encoder.cpp tests/native/test_parser.cpp -o /tmp/cjson5-parser-asan
/tmp/cjson5-parser-asan
clang++ -std=c++14 -Wall -Wextra -Werror -O1 -g -fsanitize=address,undefined -fno-omit-frame-pointer -Isrc/native src/native/parser.cpp src/native/encoder.cpp tests/native/test_encoder.cpp -o /tmp/cjson5-encoder-asan
/tmp/cjson5-encoder-asan
```

Use the `sanitizers` job in verification.yml for instrumented Python binding
cleanup and surviving-worker checks. Reproduce its commands in a disposable checkout so an
instrumented extension does not replace a normal local build. Linux uses
`LD_PRELOAD` with Clang's ASan runtime; macOS uses `DYLD_INSERT_LIBRARIES` and
must re-export it inside the Python parent for subprocess tests (see the
[M3 record](development.md#m3-local-validation-record)). LeakSanitizer is disabled
for the unsanitized host Python. Windows verification does not replace the Linux
sanitizer job. Record the check as pending if the host lacks the required tooling.

## Dependency updates and diagnosis

[dev.in](../requirements/dev.in) owns direct verification-tool versions and
[build.txt](../requirements/build.txt) owns backend versions. The generated
[dev.txt](../requirements/dev.txt) pins transitives/hashes across supported Python
versions and platforms. To update deliberately, use uv 0.9.29 (the generator used
for the initial lock), review the resulting diff, reinstall and run the checker:

```sh
uv pip compile requirements/dev.in --generate-hashes --universal --python-version 3.11 --output-file requirements/dev.txt
```

[Dependabot](../.github/dependabot.yml) opens weekly update PRs for Actions,
development requirements and build/release metadata. Updates are reviewed, not
automatically merged. For Python tool updates, keep `dev.in`, `build.txt` and the
universal hashed `dev.txt` consistent; regenerate the lock with the command above
before merging if the bot used a different generator or platform. CI's complete
runtime/platform matrix remains required evidence. Coordinate cibuildwheel
updates in the action pin, release dependency group and runbook. Update explicit
Lychee/actionlint versions and the actionlint checksum deliberately as well.

For a stale import, inspect the printed facade and `_core` paths and remove only
identified obsolete build artifacts; never set `PYTHONPATH` to hide a broken
build. For a focused rerun, use root discovery with `-p test_decoder.py` (or the
affected module), then rerun the shared checker after behavior changes. Confirm
`cmake`/compiler availability separately from Python dependency errors. A check
failure report includes the failed command, error, host and what did not execute.
