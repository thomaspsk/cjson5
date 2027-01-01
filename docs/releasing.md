# PyPI rollout and release runbook

Stable **0.1.12** (tag `v0.1.12`) is published on
[PyPI](https://pypi.org/project/cjson5/0.1.12/) and
[GitHub](https://github.com/thomaspsk/cjson5/releases/tag/v0.1.12).
It moves the malformed-document error scan to C-level counting and searches and
retains the 0.1.11 decoding and 0.1.10 input policies.
The [release evidence](#published-stable-release--0112) records the reviewed
source, immutable build, exact-artifact promotion and successful installation
suites on both indexes. The [full comparison](benchmarking.md#0112-candidate)
retains the actual pre-publication measurement identity.

Stable **0.1.10** is published on [PyPI](https://pypi.org/project/cjson5/0.1.10/)
and [GitHub](https://github.com/thomaspsk/cjson5/releases/tag/v0.1.10). It fixes
malformed-binary error classification and strict-mode surrogate acceptance.
The [release evidence](#published-stable-release--0110) records the immutable
build, 26 artifacts and successful five-architecture checks on both indexes.
Earlier [0.1.9 evidence](#published-stable-release--019) remains historical.

Current documentation and benchmarks use the intended release version and tag.
Set `project.version` before building/measuring, preserve historical report
metadata and choose an unused version before following this runbook. Never
reuse a published tag or package filename.

## Rollout

| Stage | Deliverable and exit criteria | Latest completed release (0.1.12) |
| --- | --- | --- |
| R0: repository readiness | Reviewed source, current README/metadata/benchmarks and maintainer-authorized release. | PR #69 merged after all 32 CI checks passed; final local checks and README metadata checks passed. |
| R1: release artifacts | Immutable tag/build, tested source and portable wheels, matching manifest. | Tagged build [52843924548](https://github.com/thomaspsk/cjson5/actions/runs/52843924548) passed the complete 26-file matrix. |
| R2: index rehearsal | Exact-file TestPyPI upload, all five architecture installation suites and rendered description review. | Rehearsal [52847601517](https://github.com/thomaspsk/cjson5/actions/runs/52847601517), attempt 1, passed all five installation suites, exact-file checks and rendered README/link review. |
| R3: public candidate | Promote exact rehearsed artifacts; mark prereleases accordingly. | Historical prerelease evidence remains below; no new prerelease was needed. |
| R4: stable release | Promote exact rehearsed artifacts and verify production installation. | Promotion [52848190296](https://github.com/thomaspsk/cjson5/actions/runs/52848190296) passed exact-artifact upload and all five production installation suites. |

Use roughly one to two weeks of candidate feedback as a starting point, extending
it when bugs or missing platform evidence warrant it. A calendar date alone does
not establish readiness. Additional runtimes, true streaming, a CLI, class-based
stdlib compatibility and musl wheels remain separate follow-up designs.

## Distribution matrix

| Platform | Architecture | Wheel baseline |
| --- | --- | --- |
| Linux | x86-64 | manylinux_2_28 (glibc 2.28+) |
| Linux | arm64 / aarch64 | manylinux_2_28 (glibc 2.28+) |
| macOS | Apple silicon / arm64 | macOS 11+ |
| macOS | Intel / x86-64 | macOS 11+ |
| Windows | x64 / AMD64 | win_amd64 |

Each target builds GIL-enabled CPython 3.11, 3.12, 3.13, 3.14 and 3.15: **25 wheels plus
one sdist**. cibuildwheel repairs Linux wheel dependencies/tags and runs all
semantic/async modules against each installed wheel. Native and binding sanitizer
checks and the existing source-install matrix also gate non-PR release builds.
CI exercises the matrix for each candidate. Each candidate requires its own tagged build and index installation checks.
Historical index evidence does not establish availability for a new version. The sdist requires a C++14 compiler and Python development
headers.

Python 3.15 is included in the successful 0.1.12 verification and portable-wheel
matrix. Index installation suites use Python 3.12 on all five architectures;
the tagged build tests each of the 25 wheels. Historical release records below
retain their original 3.11–3.14 matrix.

The [M4 CI run](https://github.com/thomaspsk/cjson5/actions/runs/49432041822)
passed the existing Python 3.11–3.14 Linux x86-64/arm64, macOS arm64 and Windows
matrix plus native/binding sanitizers. Those runner-local wheels do not establish
manylinux or macOS Intel wheel compatibility. PyPy, free-threaded CPython,
subinterpreters, abi3, Windows arm64 and 32-bit platforms are outside this rollout.

## One-time maintainer setup

Both package-index publishers were exercised successfully with `rc2`. The
`pypi` and `testpypi` GitHub environments exist with release-tag restrictions; `pypi`
requires maintainer approval. The production stable 0.1.12 release is published. See
[release evidence](#release-evidence) for the checked state; the instructions
below also apply when setting up a replacement repository or publisher.

1. Create/verify PyPI and TestPyPI accounts, with two-factor authentication and
   recovery details. These indexes use separate accounts and project records.
2. Create GitHub environments `testpypi` and `pypi` in `thomaspsk/cjson5`. Restrict
   publishing to release tags. Configure `pypi` with a required maintainer reviewer
   so approval follows inspection of the concrete build and rehearsal results.
3. Register a pending trusted publisher on each index. Use project name `cjson5`,
   owner `thomaspsk`, repository `cjson5`, workflow filename **`publish.yml`**,
   and the matching environment name (`testpypi` or `pypi`). The first successful
   upload creates that index's project. Pending publishers do not reserve names.
4. Confirm repository access/branch protections and protect release tags from
   accidental replacement. Enable Actions for this repository and review the
   selected action versions before merging the release workflows.

Follow the official [new-project trusted publishing guide](https://docs.pypi.org/trusted-publishers/creating-a-project-through-oidc/)
and [PyPA publishing workflow guide](https://packaging.python.org/en/latest/guides/publishing-package-distribution-releases-using-github-actions-ci-cd-workflows/).
The workflows use short-lived OIDC credentials and default publish attestations;
there are no PyPI API-token secrets to store in this repository.

## Documentation preflight

Complete this check in the release preparation PR **before tagging or building
release distributions**:

1. Choose a new version in `project.version` in `pyproject.toml`. Match its full
   spelling, including any `rcN` suffix, in the README's release status,
   PyPI link, PyPI and TestPyPI install commands, changelog entry and current
   release instructions. The tag/build name must be `v<project.version>`.
2. Review current release references with
   `rg -n '0[.]1[.]0|rc[0-9]+|v[0-9]+' README.md CHANGELOG.md docs/releasing.md docs/benchmarking.md docs/performance.md pyproject.toml`.
   Check other changed docs for active install/version examples. Preserve older
   changelog entries, release evidence and benchmark build identifiers as history;
   do not relabel old measurements or passing runs as results for the new version.
   README links to repository files must be absolute GitHub URLs: relative links
   resolve under the package-index project URL and return 404. The offline
   checkout link check does not establish that rendered index links work.
3. Follow [benchmarking the upcoming release](benchmarking.md#benchmark-the-upcoming-release)
   on the development/release-preparation branch after setting its version.
   Rebuild and verify that branch, run the measured suite with pinned references,
   retain reviewed reports and the measured commit/build identity, and update
   the README, benchmark guide and performance overview in the same release PR.
   Label the current measurements with the upcoming `project.version`,
   with only that candidate and the reference libraries in the README table;
   keep older RC comparisons in the benchmark guide/history. Do not wait until after merge
   or publication to pull the candidate from PyPI. Rerun if library code, build
   inputs or the benchmark harness changes; docs-only follow-ups can retain the
   measured commit. This is release preparation, not a benchmark on every CI run.
   Regenerate the main README comparison from that report with
   `python tools/update_readme.py --report benchmarks/results/REPORT.json`, then
   run `python tools/update_readme.py --check`. A focused before/after table alone
   does not complete this step. The shared verifier and maintenance CI reject
   stale versions, changed measured inputs and manual table drift.
4. Describe the candidate being built without claiming unperformed checks or
   uploads. Mark its evidence pending, identify the latest published candidate
   separately, and link the README to the live release evidence for status.
5. After the benchmark reports and docs are ready, build the final preparation
   distributions with the shared verifier. Inspect the retained sdist's `README.md` and
   `PKG-INFO`, and the wheel's `*.dist-info/METADATA`. Confirm their description
   matches the approved README and that version/install examples identify the
   candidate. Run strict `twine check` and the Markdown link/consistency checks.
   Review the TestPyPI-rendered description and open its documentation/benchmark
   links before production promotion.

PyPI reads the README from uploaded distribution metadata, not from GitHub main.
Merging README edits or creating a GitHub release does not refresh that metadata.
Do not defer version or installation-example edits until after publication: they
must be in the reviewed commit used to build the distributions. After publication,
record actual run IDs, artifact hashes and installation results in the live
evidence and changelog. A further README correction on PyPI needs a new version
and build; never move a release tag or replace published files.

## Prepare the candidate

`project.version` in [pyproject.toml](../pyproject.toml) is authoritative.
`setup.py` only defines the native extension and compiler options. Tests and
release tools read the version without importing cjson5 during a build.
The SPDX expression describes the existing CC0 project dedication and bundled
Unicode License v3 data; both original license notices remain included.

1. Complete the [documentation preflight](#documentation-preflight) for
   `0.1.12`, then merge its preparation PR and any candidate fixes into `main`.
   Published files cannot be replaced; later candidates must use a new version.
2. Follow [verification setup](verification.md#setup), then retain the checked
   artifacts in a new or empty output directory:

   ```sh
   .venv/bin/python tools/verify.py --output-dir /tmp/cjson5-0.1.12
   ```

3. Review the green aggregate **CI** check, including its distribution builds.
   PR artifacts are previews and cannot be published. Build failures must be resolved rather
   than silently removing a platform or Python version from the advertised matrix.
4. Create the new immutable tag `v0.1.12` on the reviewed main commit and push
   it. The tag, build-run head and artifact manifest must all identify that same
   commit. Do not move or reuse `v0.1.0rc1`; its current provenance mismatch is
   recorded below. Pushing the new tag starts
   [wheels.yml](../.github/workflows/wheels.yml),
   which calls the same complete CI workflow and builds all wheels from one
   sdist. A manual run on the same commit is also supported. Creating a tag does not upload to either package index.
5. Record the successful run ID, commit, matrix results and downloadable
   `release-distributions` artifact. It contains `dist/` and `manifest.json`.
   The manifest records the version, full commit and SHA-256 of all 26 files.
   Metadata, typing, native extension and both license notices are checked.

The build uses [cibuildwheel](https://cibuildwheel.pypa.io/en/stable/ci-services/)
4.4.0. Its selection and baselines live in pyproject.toml; the runner/architecture
matrix lives in [distributions.yml](../.github/workflows/distributions.yml), and
the expected complete set lives in [check_release.py](../tools/check_release.py). Update all three together when
intentionally changing the distribution matrix.

## Rehearse on TestPyPI

Run **Publish reviewed distributions** ([publish.yml](../.github/workflows/publish.yml))
using the release tag as the selected ref. Set `index=testpypi` and
`build_run_id` to the successful wheels run. Set `BUILD_RUN_ID` to that run ID;
the tag below is derived from the checked-out candidate's version:

```sh
gh workflow run publish.yml --ref "v$(.venv/bin/python tools/check_release.py --print-version)" -f index=testpypi -f build_run_id="$BUILD_RUN_ID"
```

For production promotion, use this candidate's same successful saved build ID.
Do not re-upload a previously published version.

The workflow rejects untagged refs, tags outside main history, unsuccessful or
PR builds, other build workflows, commit/version mismatches, missing targets,
runtime dependencies and altered hashes. Before downloading, the verifier checks
the build identity and selects one unexpired `release-distributions` artifact
from that run. Both jobs download by that same artifact ID. Archive checks reject
links, duplicate paths, unexpected roots and parent-directory components.
The publishing job has the OIDC permission and runs without checking out or
executing package source.

After upload, the workflow installs the exact candidate with `--only-binary=:all:`
and `--no-deps` from TestPyPI on all five architecture targets using Python 3.12.
It retries briefly for index propagation, verifies installed metadata/imports,
then runs the full semantic/async modules. The release build already tested all
five Python versions. Review the TestPyPI description, file list, license metadata
and attestations and require a green publishing/smoke run before promotion.

No extra package index is used: cjson5 has no runtime dependencies, so there is
no reason to mix TestPyPI and production dependency resolution.

## Publish to PyPI

Dispatch the same workflow on the same tag with `index=pypi` and the **same
build run ID**. The verifier requires TestPyPI's complete file names and hashes
to match the saved artifact before the production job can run. Review the
TestPyPI smoke results and the production environment deployment, then approve
publication. The exact files are promoted; nothing is rebuilt. With the same
`BUILD_RUN_ID` used for rehearsal, dispatch:

```sh
gh workflow run publish.yml --ref "v$(.venv/bin/python tools/check_release.py --print-version)" -f index=pypi -f build_run_id="$BUILD_RUN_ID"
```

As a historical example, rc2 production publication and all five index checks passed in
[run 49689720070](https://github.com/thomaspsk/cjson5/actions/runs/49689720070),
attempt 2. The first attempt stopped before upload because the production
trusted publisher was missing; the maintainer configured it before retrying.
Do not dispatch another upload of that published version.

After the five production index-install jobs pass, confirm the PyPI description
matches the README approved before the build, then publish the GitHub Release —
a standard stage of every stable release (candidate releases are prereleases):

1. Create the release from the immutable tag with title `cjson5 <version>`; its
   notes summarize the change, measured claims and install commands, and link
   the changelog, benchmark and release-evidence sections.
2. Attach the immutable tagged build's original `manifest.json` as the sole
   asset — the exact manifest from the build run, never a regenerated copy.
3. Download the asset back and compare its bytes with the build manifest;
   record the match in the release evidence.
4. Record the release id, tag, URL, publication time and asset identity in the
   machine-readable evidence and the release-evidence table, then update the
   changelog status.

For later candidates, request installation, compatibility and API feedback.

For a stable release, select an unused version, update `project.version` and the
changelog/README, tag a new reviewed commit and repeat this process. A final release has new metadata and
artifacts; candidate wheels must never be renamed to look like final wheels.

## Failures and maintenance

Package versions/files cannot be overwritten. Keep the build artifact and run
ID until both uploads and index checks have completed. If artifacts expire,
create a new candidate rather than rebuilding different bytes under a published
version. Duplicate uploads fail visibly; the workflow does not blindly skip them.
For a partial upload, inspect existing hashes before deciding recovery; a new
candidate version is the straightforward first-release recovery path.

For a broken public release, stop promotion/announcements, assess whether to
[yank the affected release](https://docs.pypi.org/project-management/yanking/),
document the issue and publish a corrected candidate or patch. Do not move tags
or delete/reuse filenames to disguise a bad release. Address reports through
[SECURITY.md](../SECURITY.md) and [CONTRIBUTING.md](../CONTRIBUTING.md).

## Release evidence

<a id="planned-stable-release--0113"></a>
### Published stable release — 0.1.13

The alias preserves the link from the
[approved tag README](https://github.com/thomaspsk/cjson5/blob/v0.1.13/README.md),
which remains identical to uploaded metadata. Main now records completed
publication; these prose changes do not alter index descriptions. Acceptance
checked on 2027-01-01 UTC. [Machine-readable release evidence](../benchmarks/results/release-0.1.13-2027-01-01.json)
retains the artifact and index verification results.

| Item | Observed result |
| --- | --- |
| Source and authorization | The maintainer authorized the 0.1.13 preparation PR, merge and PyPI publication. [PR #70](https://github.com/thomaspsk/cjson5/pull/70) merged as `e441c883ab8393ce36b655d0867e34fb113494e9`. Codex performed self-review and release execution; no independent human code review is claimed. No protection or environment settings changed. |
| Local checks and benchmarks | All 252 tests passed on CPython 3.15.3; the fused default path is byte-identical to 0.1.12 across a 42-document differential probe ([A/B evidence](../benchmarks/results/encoding-fused-ab-0.1.13.json)), and sanitized ASan/UBSan builds produced no instrumentation findings. The [full eight-library comparison](benchmarking.md#0113-candidate) refreshes the README comparison from the 2026-12-31 measurement. |
| Measured limits | Interleaved A/B: gated default-path `dumps` medians track the untouched configured path within ±1 percentage point (parity within run-to-run variance); large default batches take the unchanged two-stage route by design. Local serialization timings do not establish HTTP or cross-platform gains. |
| PR CI | An earlier draft-head run [52898267064](https://github.com/thomaspsk/cjson5/actions/runs/52898267064) failed on missing C++ includes in the new fused writer header; the fix landed before merge. [CI 53072477038](https://github.com/thomaspsk/cjson5/actions/runs/53072477038), attempt 1, passed all 32 checks at head `0165c5332ef79ff5136d3c988c2975972892a446`. No submitted reviews or inline comments were outstanding at final inspection. |
| Dependency review and PRs | No dependency changes were made for 0.1.13; the [0.1.11 audit](dependency-audit-0.1.11.md) remains in force. No dependency PRs were open. |
| Immutable tag/build | Annotated `v0.1.13` object `9e0ec19962cb9698a823f501a6a58401d9807d74` identifies `e441c883ab8393ce36b655d0867e34fb113494e9`. [Tagged build 53083399593](https://github.com/thomaspsk/cjson5/actions/runs/53083399593), attempt 1, passed all 32 checks, CPython 3.11–3.15 source verification, sanitizers and 25 tested portable wheels from one sdist. |
| Artifact identity | Artifact `18380066093` contains all 26 files and the original [manifest](https://github.com/thomaspsk/cjson5/releases/download/v0.1.13/manifest.json). Manifest SHA-256 `f07786bc536994d4d308e72021e2c5beb1875baac6c98945106e92aa723c2a53`; ZIP SHA-256 `53a23bd261ddd191f5db7df1b860fc040de0892fb2d1c3aed2482a26a98c183f` matches GitHub. Safe paths, complete matrix, metadata, licenses, dependency policy, all hashes and approved README descriptions passed validation. Facade/sdist runtime sources match the tag, accounting for the exact standard delvewheel 1.13.4 Windows DLL-loader repair. |
| TestPyPI | [Rehearsal 53086166297](https://github.com/thomaspsk/cjson5/actions/runs/53086166297), attempt 1, passed exact-artifact upload and all five binary-only architecture installation/semantic/async suites. All 26 advertised and independently downloaded hashes match the manifest; none are yanked. The JSON API description matches the approved tag README byte-for-byte. |
| PyPI | [Promotion 53086451549](https://github.com/thomaspsk/cjson5/actions/runs/53086451549), attempt 1, passed verification, exact-artifact upload and all five production installation suites. The same saved artifacts were promoted without rebuilding. All 26 [production files](https://pypi.org/project/cjson5/0.1.13/) and independently downloaded bytes match the original manifest; none are yanked. The JSON API description matches the approved README byte-for-byte. |
| Approval and provenance | The existing production environment gate was approved under explicit maintainer release authorization after successful TestPyPI rehearsal and exact-file checks. Both indexes supply provenance metadata for all 26 files; repository/workflow/environment and statement subject digests match the manifest. Independent cryptographic signature verification was not performed. |
| GitHub | [Stable release v0.1.13](https://github.com/thomaspsk/cjson5/releases/tag/v0.1.13) is public, non-draft and not a prerelease, with the original manifest attached and its independently downloaded bytes checked. |

<a id="planned-stable-release--0112"></a>
### Published stable release — 0.1.12

The alias preserves the link from the
[approved tag README](https://github.com/thomaspsk/cjson5/blob/v0.1.12/README.md),
which remains identical to uploaded metadata. Main now records completed
publication; these prose changes do not alter index descriptions. Acceptance
checked on 2026-12-30 UTC. [Machine-readable release evidence](../benchmarks/results/release-0.1.12-2026-12-30.json)
retains the artifact and index verification results.

| Item | Observed result |
| --- | --- |
| Source and authorization | The maintainer authorized the 0.1.12 preparation PR, merge and PyPI publication. [PR #69](https://github.com/thomaspsk/cjson5/pull/69) merged as `ee865167adbd2a1e907e9865ce2bb07b52669176`. Codex performed self-review and release execution; no independent human code review is claimed. No protection or environment settings changed. |
| Local checks and benchmarks | All 251 tests passed on CPython 3.15.3; the exhaustive and randomized coordinate comparison retained 157,336 observations with zero mismatches ([before](../benchmarks/results/coordinates-0.1.12-before.json), [after](../benchmarks/results/coordinates-0.1.12-after.json), [repeat](../benchmarks/results/coordinates-0.1.12-after-repeat.json)). The [full eight-library comparison](benchmarking.md#0112-candidate) refreshes the README comparison from the 2026-12-30 measurement. |
| Measured limits | The malformed-body (`invalid`) decode median falls from 205.43 ms to 6.55/6.65 ms (−96.8%, about 31×) on the measured workload; valid-input throughput is unchanged within run-to-run variance. Local serialization timings do not establish HTTP or cross-platform gains. |
| PR CI | [CI 52670828959](https://github.com/thomaspsk/cjson5/actions/runs/52670828959), attempt 1, passed all 32 checks at head `2067855e9904315b97db4687d0a7a96470c21554`. No submitted reviews or inline comments were outstanding at final inspection. |
| Runner cancellation | The merge-commit push run [52840078246](https://github.com/thomaspsk/cjson5/actions/runs/52840078246) stopped when its macOS arm64 wheel job was cancelled with runner ID 0 and no steps; the aggregate check failed on infrastructure, not tests. The follow-up push run [52840974362](https://github.com/thomaspsk/cjson5/actions/runs/52840974362) passed and the tagged build [52843924548](https://github.com/thomaspsk/cjson5/actions/runs/52843924548) passed all 32 checks. |
| Dependency review and PRs | No dependency changes were made for 0.1.12; the [0.1.11 audit](dependency-audit-0.1.11.md) and its disposition of PRs #58/#59 remain in force. |
| Immutable tag/build | Annotated `v0.1.12` object `0cc3dd5bf29b8f3e66f98d38eab75abeb8513a03` identifies `a14a3f0bd56b82db50f262e91f644f94b792c357`. [Tagged build 52843924548](https://github.com/thomaspsk/cjson5/actions/runs/52843924548), attempt 1, passed all 32 checks, CPython 3.11–3.15 source verification, sanitizers and 25 tested portable wheels from one sdist. |
| Artifact identity | Artifact `18281235040` contains all 26 files and the original [manifest](https://github.com/thomaspsk/cjson5/releases/download/v0.1.12/manifest.json). Manifest SHA-256 `02b53985c06dc574c4ceaad6c67998ee01c7ef9f475916b8aaf6eaa9eb385038`; ZIP SHA-256 `9ce81fb6ef1d1790e89f3970f51b3f979ec40c266de266a034b8c08101eaf724` matches GitHub. Safe paths, complete matrix, metadata, licenses, dependency policy, all hashes and approved README descriptions passed validation. Facade/sdist runtime sources match the tag, accounting for the exact standard delvewheel 1.13.4 Windows DLL-loader repair. |
| TestPyPI | [Rehearsal 52847601517](https://github.com/thomaspsk/cjson5/actions/runs/52847601517), attempt 1, passed exact-artifact upload and all five binary-only architecture installation/semantic/async suites. All 26 advertised and independently downloaded hashes match the manifest; none are yanked. Rendered 0.1.12 sections, full eight-library table and working API/benchmark links were reviewed. |
| PyPI | [Promotion 52848190296](https://github.com/thomaspsk/cjson5/actions/runs/52848190296), attempt 1, passed verification, exact-artifact upload and all five production installation suites. The same saved artifacts were promoted without rebuilding. All 26 [production files](https://pypi.org/project/cjson5/0.1.12/) and independently downloaded bytes match the original manifest; none are yanked. The JSON API description matches the approved README; both the live PyPI page and identical TestPyPI description were reviewed. |
| Approval and provenance | The existing production environment gate was approved under explicit maintainer release authorization after successful TestPyPI rehearsal and exact-file checks. Both indexes supply provenance metadata for all 26 files; repository/workflow/environment and statement subject digests match the manifest. Independent cryptographic signature verification was not performed. |
| GitHub | [Stable release v0.1.12](https://github.com/thomaspsk/cjson5/releases/tag/v0.1.12) is public, non-draft and not a prerelease, with the original manifest attached and its independently downloaded bytes checked. |

<a id="planned-stable-release--0111"></a>

### Published stable release — 0.1.11

Acceptance checked on 2026-12-29 UTC. The alias preserves the link from the
[approved tag README](https://github.com/thomaspsk/cjson5/blob/v0.1.11/README.md),
which remains identical to uploaded metadata. Main now records completed
publication; these prose changes do not alter index descriptions.
[Machine-readable release evidence](../benchmarks/results/release-0.1.11-2026-12-29.json)
retains the artifact and index verification results.

| Item | Observed result |
| --- | --- |
| Source and authorization | The maintainer authorized the existing change, dependency review, PR/CI, merge, PyPI publication and closing superseded dependency PRs. [PR #67](https://github.com/thomaspsk/cjson5/pull/67) merged as `adc242d9603737df6c67e214204be4265f4bd472`. Codex performed self-review and release execution; no independent human code review is claimed. No protection or environment settings changed. |
| Local checks and benchmarks | [Decoder evidence](../benchmarks/results/decoding-strings-0.1.11-verification.json) records 246 passing tests on CPython 3.15.3 and 3.11.5 and instrumented bindings, native ASan/UBSan, 80,000 seeded parser cases plus 560 boundary cases, 20,000 randomized encoder cases and 36,176 unchanged differential observations. [Final preflight](../benchmarks/results/release-preflight-0.1.11-2026-12-29.json) passed the shared verifier, fresh wheel/source installs, strict metadata, README equality, Lychee 0.25 and actionlint with updated pins. The [full eight-library comparison](benchmarking.md#0111-candidate) refreshes all 368 rows with pyjson5 2.1.0. |
| Measured limits | Focused escaped Unicode, late-escape and long-field cases take 33–42% less time; short ASCII escapes about 7% less. Plain/unescaped and tiny cases are essentially unchanged; dense-escape controls cost 3–7% more. Local serialization timings do not establish HTTP or cross-platform gains. |
| PR CI | [CI 52425488643](https://github.com/thomaspsk/cjson5/actions/runs/52425488643), attempt 1, passed all 32 checks at head `b49400fd7f678b5007264200cf1adf17db3513e1`. No submitted reviews or inline comments were outstanding at final inspection. |
| Source-check runner routing | Initial PR run [52420250334](https://github.com/thomaspsk/cjson5/actions/runs/52420250334) passed all 25 wheels and other executed checks, but three macOS arm64 source jobs were cancelled with runner ID 0 and no steps. GitHub annotations reported hosted-runner acquisition failure and arm64 capacity constraints; their selective retry also remained unassigned. The source matrix now uses the existing standard Intel macOS label. All 20 combinations and test commands, 25 wheels including all five Apple-silicon versions, both five-architecture index suites, concurrency limits and required CI remain. Current-head CI and the tagged build passed after this documented routing change. |
| Dependency review and PRs | [Audit](dependency-audit-0.1.11.md) checked all 44 Python pins, seven action pins and maintenance tools. Updated docutils, markdown-it-py, pygments, optional pyjson5 and Lychee; no runtime dependencies were added. PRs [#58](https://github.com/thomaspsk/cjson5/pull/58) and [#59](https://github.com/thomaspsk/cjson5/pull/59) were closed after PR #67 merged their same sole pyjson5 2.1.0 change; both current diffs were rechecked. |
| Immutable tag/build | Annotated `v0.1.11` object `a45fe95d61d994537c4ff8e8f130053a68cc67c7` identifies `adc242d9603737df6c67e214204be4265f4bd472`. [Tagged build 52428980394](https://github.com/thomaspsk/cjson5/actions/runs/52428980394), attempt 1, passed all 32 checks, CPython 3.11–3.15 source verification, sanitizers and 25 tested portable wheels from one sdist. The duplicate main-push run was stopped to avoid runner competition. |
| Artifact identity | Artifact `18107905141` contains all 26 files and the original [manifest](https://github.com/thomaspsk/cjson5/releases/download/v0.1.11/manifest.json). Manifest SHA-256 `a1979147565eff0810931c0f6cb1129ca1b8d9a27cb8b8d68d1e0544e4939641`; ZIP SHA-256 `07a3b2c8fc1f294f492bfb110ffab5436ac3ed2fe9b9195b8bcf801eae5cfe8b` matches GitHub. Safe paths, complete matrix, metadata, licenses, dependency policy, all hashes and approved README descriptions passed validation. Facade/sdist runtime sources match the tag, accounting for the exact standard delvewheel 1.13.4 Windows DLL-loader repair. |
| TestPyPI | [Rehearsal 52431879700](https://github.com/thomaspsk/cjson5/actions/runs/52431879700), attempt 5, passed exact-artifact upload and all five binary-only architecture installation/semantic/async suites. All 26 advertised and independently downloaded hashes match the manifest; none are yanked. Rendered 0.1.11 sections, full eight-library table and working API/benchmark links were reviewed. Attempts 1–4 left only the Apple-silicon check unassigned with no steps for about five minutes each; only that stalled check was requeued, retaining the upload and other passing results. |
| PyPI | [Promotion 52435753559](https://github.com/thomaspsk/cjson5/actions/runs/52435753559), attempt 2, passed verification, exact-artifact upload and all five production installation suites. The same saved artifacts were promoted without rebuilding. All 26 [production files](https://pypi.org/project/cjson5/0.1.11/) and independently downloaded bytes match the original manifest; none are yanked. The JSON API description matches the approved README; both the live PyPI page and identical TestPyPI description were reviewed. The first attempt left only Intel macOS unassigned with no steps for about five minutes; that installation check was requeued, retaining publication and the four completed platform checks. |
| Approval and provenance | The existing production environment gate was approved under explicit maintainer release authorization after successful TestPyPI rehearsal, exact-file checks and rendered description/link review. Both indexes supply provenance metadata for all 26 files; repository/workflow/environment and statement subject digests match the manifest. Independent cryptographic signature verification was not performed. |
| GitHub | [Stable release v0.1.11](https://github.com/thomaspsk/cjson5/releases/tag/v0.1.11) is public, non-draft and not a prerelease, with the original manifest attached and its independently downloaded bytes checked. |

<a id="planned-stable-release--0110"></a>

### Published stable release — 0.1.10

The alias preserves links from the [approved tag README](https://github.com/thomaspsk/cjson5/blob/v0.1.10/README.md),
which remains identical to uploaded metadata. GitHub main now shows the completed
publication status; those prose changes do not modify existing index descriptions.
Acceptance checked on 2026-12-24 UTC.

| Item | Observed result |
| --- | --- |
| Authorization and source | The maintainer requested commit/PR, CI fixes, merge and PyPI publication. [PR #65](https://github.com/thomaspsk/cjson5/pull/65) merged as `a1bbf4185c4c2edc0f5fc162c42729563e3de683` after PR CI [51402685360](https://github.com/thomaspsk/cjson5/actions/runs/51402685360), attempt 9, passed all 32 checks. Codex performed self-review; no independent human code review is claimed. Successful checks were retained through runner-capacity retries; no source fix or reduced coverage was needed. |
| Local checks and benchmarks | All 241 tests passed on CPython 3.15.3 and 3.11.5, plus native/binding ASan/UBSan, 80,000 seeded parser cases, 20,000 randomized encoder cases and fresh wheel/source installs. The 36,176-observation differential found only intended policy changes. [Local evidence](../benchmarks/results/decoding-correctness-0.1.10-verification.json) and [fresh full eight-library comparison](benchmarking.md#0110-candidate) retain measured identities. Strict Unicode validation adds about 4% on the measured workload; no HTTP gain is claimed. |
| Immutable tag and build | Annotated `v0.1.10` object `4a1329d4bdbdecb901dedbee4a674e600440324a` identifies `a1bbf4185c4c2edc0f5fc162c42729563e3de683`. Tagged build [51415225542](https://github.com/thomaspsk/cjson5/actions/runs/51415225542), attempt 12, passed all 32 checks, CPython 3.11–3.15 verification, sanitizers and all 25 tested portable wheels from one sdist. The duplicate main-push run was stopped to avoid competition. The first tagged attempt failed the existing CPython 3.12 Intel helper-thread scheduling assertion. The native Detached/GIL-release scope is unchanged from 0.1.9; the identical PR Intel wheel suite passed, as did 30 focused local repetitions. A manual selective retry was used without skipping the test or relaxing its assertion. Successful runtime/wheel results were retained through runner-capacity retries. |
| Artifact identity | Artifact `17717727200` contains 25 wheels, one sdist and the original [manifest](https://github.com/thomaspsk/cjson5/releases/download/v0.1.10/manifest.json). Manifest SHA-256 `8a7894d61f2802b85a2f330ebd9b220dc311a1446d442ff2f5170de174bb579e`; ZIP SHA-256 `bd3f6bebb1c56be644bdb6afd783f7c9734c3b949516ec379a1fdc57f465c005` matches GitHub. Safe paths, complete matrix, metadata, licenses, dependencies, all file hashes and approved README descriptions passed validation. |
| TestPyPI | Rehearsal [51464609010](https://github.com/thomaspsk/cjson5/actions/runs/51464609010), attempt 2, passed upload and all five architecture binary-only installation/semantic/async suites. All 26 advertised and independently downloaded hashes match the manifest; none are yanked. The maintainer confirmed the rendered version sections, eight-library table and working API/benchmark links after the agent browser encountered a CAPTCHA. Only the failed macOS installation checks were retried; the successful upload was retained. |
| PyPI | Promotion [51467742595](https://github.com/thomaspsk/cjson5/actions/runs/51467742595), attempt 3, passed verification, exact-artifact upload and all five production installation suites. The same saved build was promoted without rebuilding. All 26 [production files](https://pypi.org/project/cjson5/0.1.10/) and independently downloaded bytes match the manifest; none are yanked. The production JSON API description exactly matches the approved README. A CAPTCHA prevented a separate agent visual production-page review; the maintainer had confirmed the identical TestPyPI description and links before promotion. Only the unassigned arm64 installation check was retried; publication was not repeated. |
| Approval and provenance | The existing production environment gate was approved under the maintainer’s explicit release authorization after successful TestPyPI rehearsal and exact-file/README checks. No protection settings changed. Both indexes provide provenance metadata for all 26 files; repository/workflow/environment and statement subject digests match the manifest. Independent cryptographic signature verification was not performed. |
| GitHub | [Stable release v0.1.10](https://github.com/thomaspsk/cjson5/releases/tag/v0.1.10) is public, non-draft and not a prerelease, with the original manifest attached and its downloaded bytes checked. |

<a id="planned-stable-release--019"></a>

### Published stable release — 0.1.9

Acceptance evidence checked on 2026-12-23 UTC. The alias preserves links
from the approved pre-publication README, which remains identical to uploaded metadata.

| Item | Observed result |
| --- | --- |
| Scope and authorization | Profile decoding parsing, object construction and per-call overhead; optimize the biggest measured costs, preserve callback safety, verify correctness, retain before/after benchmarks and update the full README comparison. The maintainer explicitly requested commit/PR, CI fixes, merge and PyPI release. Codex performed self-review; no independent human review is claimed. |
| Review and source | [PR #63](https://github.com/thomaspsk/cjson5/pull/63) merged as `0404e8af047f965423dd7cbd501798767a959509` after [CI 51223063194](https://github.com/thomaspsk/cjson5/actions/runs/51223063194), attempt 6, passed all 32 checks at head `dc6dac9d0c9237d67d6855b8cde4fe44fcfa0eea`. Attempt 1 passed 28 jobs, including all 25 tested portable wheels and artifact validation. Three macOS runtime jobs were cancelled without runner assignment or test steps; GitHub annotations reported hosted-runner acquisition failure and macOS arm64 capacity constraints. Only unsuccessful/cancelled checks were requeued, retaining successful jobs. Attempt 2 passed the macOS 3.13 check; two other macOS checks remained queued with no runner or steps. That stalled attempt was cancelled and only unsuccessful checks were requeued again. Attempt 3 passed macOS 3.12 and retained 30 successful checks; the sole remaining macOS 3.11 job was unassigned with no steps. Only that stalled check and its aggregate gate were requeued. Attempt 4 left that final check unassigned for over five minutes with no steps; it was requeued again, retaining all successful checks. Attempt 5 also left that same check unassigned for over five minutes with no steps; the unsuccessful checks were requeued again. No submitted reviews or inline threads were present at final inspection. |
| Local verification | All 234 root tests passed on CPython 3.15.3 and 3.12.8, and with an instrumented binding build. Native Clang ASan/UBSan passed 80,000 seeded parser cases and 20,000 randomized encoder cases plus boundaries. Old/new differential checks matched 36,176 exact observations across 2,261 inputs and 16 modes. Shared verification and final preflight passed native checks, benchmark smoke, strict metadata/archive checks and fresh wheel/source installs. New decoder regressions run in every installed-artifact semantic suite. Final sdist README/PKG-INFO and wheel METADATA match the approved README. [Retained implementation evidence](../benchmarks/results/decoding-0.1.9-verification.json). |
| Benchmarks | [Matched decoding results](benchmarking.md#019-decoding) and the [full eight-library suite](benchmarking.md#019-candidate) retain actual source/build/harness identity. All 368 full-suite fingerprints match the historical 0.1.8 suite. Focused strict-byte workloads improve 8–13% on larger ASCII-heavy objects; tiny, Unicode-heavy and float-heavy inputs change little. Documentation follow-ups do not change measured source/build/harness inputs. Memory limits are recorded; local timing is not an HTTP throughput claim. |
| Immutable tag and tagged build | Annotated `v0.1.9` object `28421aa51ca56b67bcdfdf110e1cea6bc1433142` identifies reviewed main commit `0404e8af047f965423dd7cbd501798767a959509`, the PR #63 merge. [Tagged build 51230646373](https://github.com/thomaspsk/cjson5/actions/runs/51230646373), attempt 3, passed all 32 checks, CPython 3.11–3.15 verification, native/binding sanitizers and all 25 tested portable wheels from one sdist. The duplicate main-push CI 51230589467 was stopped to avoid runner competition. Attempt 1 passed 27 checks; macOS 3.13, macOS 3.14 and the macOS arm64 wheel job were cancelled with runner ID 0 and no steps. GitHub annotations reported hosted-runner acquisition failure and macOS arm64 capacity constraints. Only unsuccessful/cancelled checks and their dependent gates were requeued, retaining successful results. Attempt 2 passed macOS 3.14, all 25 wheels and bundle collection, retaining 30 successful checks. The last macOS 3.13 job remained unassigned with no steps; only that stalled check and its aggregate gate were requeued, retaining the original artifact. |
| Artifact and manifest | Immutable artifact `17622126866` contains 25 wheels, one sdist and the original [manifest.json](https://github.com/thomaspsk/cjson5/releases/download/v0.1.9/manifest.json). Manifest SHA-256: `59a26b0afb3102e4fa94ab4a64559601bc095298e70796d4a92980d70dda0827`. Provenance passed before download; ZIP SHA-256 `7e27f0ccfe4917421406b8bcf5558ffb62defeaeddd46fbd92cbd7aec3f76ade` matches GitHub's artifact digest. Safe paths, complete matrix, metadata, license/dependency policy, all 26 file hashes and every approved README description passed validation. |
| TestPyPI | [Rehearsal 51236832677](https://github.com/thomaspsk/cjson5/actions/runs/51236832677), attempt 1, passed upload and all five binary-only architecture installation/semantic/async suites. All 26 advertised and independently downloaded hashes match the manifest; none are yanked. The description matches the approved README. Both rendered 0.1.9 benchmark sections/install examples and API/benchmark links were reviewed. |
| PyPI | [Promotion 51237984545](https://github.com/thomaspsk/cjson5/actions/runs/51237984545), attempt 5, passed verification, exact-artifact upload and all five production installation suites. The same saved build was promoted without rebuilding. All 26 [production files](https://pypi.org/project/cjson5/0.1.9/), advertised hashes and independently downloaded bytes match the original manifest; none are yanked. The actual page was reviewed with both benchmark sections showing 0.1.9 and the approved description. Attempt 1 retained six successes, including publication, while the Apple silicon index-install job remained unassigned with no steps for over three minutes. Only that stalled installation check was requeued; the upload was not repeated. Attempt 2 also left that same install check unassigned with no steps for over three minutes; only that check was requeued again, retaining publication. Attempt 3 gave that job over ten minutes in the queue without runner assignment or steps; only that stalled check was requeued again. Attempt 4 again left the same install job unassigned with no steps for over three minutes; only that check was requeued. |
| Production approval | The existing `pypi` environment gate was approved under the maintainer's explicit release authorization after successful TestPyPI rehearsal, independent exact-file/README checks and production provenance verification. No protection settings were changed. |
| Provenance metadata | Both indexes provide provenance metadata for all 26 files. Publisher repository/workflow/environment and statement subject digests match the expected manifest. Independent cryptographic signature verification was not performed. |
| GitHub | [Stable release v0.1.9](https://github.com/thomaspsk/cjson5/releases/tag/v0.1.9) is public, non-draft and not a prerelease, with the original manifest attached. Its independently downloaded bytes match the validated original manifest. |

<a id="planned-stable-release--018"></a>

### Published stable release — 0.1.8

Acceptance evidence checked on 2026-12-22 UTC. The alias preserves links
from the approved pre-publication README, which remains identical to uploaded metadata.

| Item | Observed result |
| --- | --- |
| Scope and authorization | Profile and optimize non-ASCII encoding, preserve callback safety, verify correctness, retain before/after benchmarks and update the full README comparison. The maintainer explicitly requested commit/PR, CI fixes, merge and PyPI release. Codex performed delegated self-review; no independent human review is claimed. |
| Review and source | [PR #61](https://github.com/thomaspsk/cjson5/pull/61) merged as `bf11f8d0c5f06e0d8b49f6d483f95d5d1e50f80f` after [CI 51134087925](https://github.com/thomaspsk/cjson5/actions/runs/51134087925), attempt 3, passed all 32 checks at head `f55e34712883d9788a8c991ef5d25714360595ff`. The initial [CI 51128385568](https://github.com/thomaspsk/cjson5/actions/runs/51128385568) exposed MSVC C2104 when passing the CPython Unicode-kind bit field by reference; the fix copies it into an ordinary unsigned value. The obsolete run was cancelled and all measurements/local checks were refreshed before the successful current-head run. At the fixed head, attempt 1 passed 28 jobs; three macOS jobs were cancelled without runner assignment or test steps and annotated with hosted-runner acquisition failure. Only unsuccessful/cancelled checks were requeued; the successful jobs were retained. Attempt 2 passed 30 jobs while macOS 3.15 remained unassigned with no steps; that stalled check and its aggregate gate were requeued again. No submitted reviews or inline threads were present at final inspection. |
| Local verification | All 229 root tests passed on CPython 3.15.3 and 3.12.8, and with an instrumented binding build. Native Clang ASan/UBSan passed, including 80,000 seeded parser cases and 20,000 randomized Unicode encoder cases plus boundary/domain checks. Shared verification and final preflight passed native checks, benchmark smoke, strict metadata/archive checks and fresh wheel/source installs. New Unicode regressions run in every installed-artifact semantic suite. Final sdist README/PKG-INFO and wheel METADATA match the approved README. [Retained implementation evidence](../benchmarks/results/unicode-encoding-0.1.8-verification.json). |
| Benchmarks | [Matched Unicode results](benchmarking.md#018-unicode-encoding) and the [full eight-library suite](benchmarking.md#018-candidate) retain actual source/build/harness identity. All 368 full-suite fingerprints match the historical 0.1.7 suite. Documentation follow-ups do not change measured source/build/harness inputs. Memory tradeoffs and remaining gaps are recorded; local timing is not an HTTP throughput claim. |
| Immutable tag and tagged build | Annotated `v0.1.8` object `548606b590acb55d1080424d317f62daa399ee5f` identifies reviewed main commit `bf11f8d0c5f06e0d8b49f6d483f95d5d1e50f80f`, the PR #61 merge. [Tagged build 51141143450](https://github.com/thomaspsk/cjson5/actions/runs/51141143450), attempt 4, passed all 32 checks, CPython 3.11–3.15 verification, native/binding sanitizers and all 25 tested portable wheels from one sdist. Earlier tagged attempts retained 30 successful jobs, including complete artifact validation, while macOS 3.14 remained unassigned with no steps. Only that stalled check and its aggregate gate were requeued; the same artifact was retained. The duplicate main-push CI 51141076524 was stopped to avoid runner competition. |
| Artifact and manifest | Immutable artifact `17581989894` contains 25 wheels, one sdist and the original [manifest.json](https://github.com/thomaspsk/cjson5/releases/download/v0.1.8/manifest.json). Manifest SHA-256: `b7d27357268def0a9e0e4757b2d8753a91a2eb1739c60c7ee55303883551f68b`. Provenance passed before download; ZIP SHA-256 `37ab5ff0cacf978fa413a70b644c98b0c005e804448fd96099c3b4f6bb63cec6` matches GitHub's artifact digest. Safe paths, complete matrix, metadata, license/dependency policy, all 26 file hashes and every approved README description passed validation. |
| TestPyPI | [Rehearsal 51148812853](https://github.com/thomaspsk/cjson5/actions/runs/51148812853), attempt 2, passed upload and all five binary-only architecture installation/semantic/async suites. All 26 advertised and independently downloaded hashes match the manifest; none are yanked. The description matches the approved README. Both rendered 0.1.8 benchmark sections/install examples and API/benchmark links were reviewed. The first rehearsal attempt retained six successes while the Apple silicon installation job remained unassigned with no steps; only that cancelled check was requeued, without repeating upload. |
| PyPI | [Promotion 51150273111](https://github.com/thomaspsk/cjson5/actions/runs/51150273111), attempt 5, passed verification, exact-artifact upload and all five production installation suites. The same saved build was promoted without rebuilding. All 26 [production files](https://pypi.org/project/cjson5/0.1.8/), advertised hashes and independently downloaded bytes match the original manifest; none are yanked. The actual page was reviewed with both benchmark sections showing 0.1.8 and the approved description. Earlier promotion attempts retained six successes while the Apple silicon installation job remained unassigned with no steps; only that cancelled check was requeued, without repeating upload. |
| Production approval | The existing `pypi` environment gate was approved under the maintainer's explicit release authorization after successful TestPyPI rehearsal, independent exact-file/README checks and production provenance verification. No protection settings were changed. |
| Provenance metadata | Both indexes provide provenance metadata for all 26 files. Publisher repository/workflow/environment and statement subject digests match the expected manifest. Independent cryptographic signature verification was not performed. |
| GitHub | [Stable release v0.1.8](https://github.com/thomaspsk/cjson5/releases/tag/v0.1.8) is public, non-draft and not a prerelease, with the original manifest attached. Its independently downloaded bytes match the validated original manifest. |

<a id="planned-stable-release--017"></a>

### Published stable release — 0.1.7

Acceptance evidence checked on 2026-12-22 UTC. The alias preserves links
from the approved pre-publication README, which remains identical to uploaded metadata.

| Item | Observed result |
| --- | --- |
| Scope and authorization | Baseline encoder profiling/optimization, callback safety, before/after benchmarks and full README updates. The maintainer explicitly requested commit/PR, waiting for CI and release to PyPI. Codex performed delegated self-review; no independent human review is claimed. |
| Review and source | [PR #56](https://github.com/thomaspsk/cjson5/pull/56) merged as `147a560d944bca9fa966b5460f25ead1fa2ee176` after [CI 50971173758](https://github.com/thomaspsk/cjson5/actions/runs/50971173758), attempt 2, passed all 32 checks at head `36931cbe818d57a105acd2aed8bd255565d84d71`. Attempt 1 had 29 successful jobs and one macOS 3.14 job with no runner assignment; only cancelled checks were requeued. No tests ran in that unassigned job. No submitted reviews or inline threads were present at inspection. [PR #57](https://github.com/thomaspsk/cjson5/pull/57) merged the approved package description after [maintenance CI 50974885520](https://github.com/thomaspsk/cjson5/actions/runs/50974885520). |
| Local verification | All 222 root tests passed on CPython 3.15.3 and 3.12.8, and with an instrumented binding build. Native Clang ASan/UBSan passed, including 80,000 seeded parser cases and expanded encoder growth/Unicode/limit checks. Shared verification and final description preflight passed native checks, benchmark smoke, strict metadata/archive checks and fresh wheel/source installs. Final sdist README/PKG-INFO and wheel METADATA match the approved README. [Retained implementation evidence](../benchmarks/results/baseline-encoding-0.1.7-verification.json). |
| Benchmarks | [Matched baseline encoder results](benchmarking.md#017-baseline-encoding) and the [full eight-library suite](benchmarking.md#017-candidate) retain actual source/build/harness identity. All 368 full-suite fingerprints match the historical 0.1.6 suite. Documentation follow-ups did not change measured source/build/harness inputs. Memory tradeoffs and remaining gaps are recorded. |
| Immutable tag and tagged build | Annotated `v0.1.7` object `1d376f0663346bb7eb13fa776980229578d67e4f` identifies reviewed main commit `82202339c3e51a57f258a99ecee3a1058eee9e75`, the PR #57 merge. [Tagged build 50975582755](https://github.com/thomaspsk/cjson5/actions/runs/50975582755), attempt 1, passed all 32 checks, CPython 3.11–3.15 verification, native/binding sanitizers and all 25 tested portable wheels from one sdist. |
| Artifact and manifest | Immutable artifact `17513037264` contains 25 wheels, one sdist and the original [manifest.json](https://github.com/thomaspsk/cjson5/releases/download/v0.1.7/manifest.json). Manifest SHA-256: `f6f4077701da7c3149571bc1599ffdcfff80294c56170cce91f1bc64e4d37aa2`. Provenance passed before download; ZIP SHA-256 `2336bd4732a57912bb2f3f4b60b899ce5eff1e0edbe265f5411ebca2e3508e9f` matches GitHub's artifact digest. Safe paths, complete matrix, metadata, license/dependency policy, all 26 file hashes and every approved README description passed validation. |
| TestPyPI | [Rehearsal 50977986218](https://github.com/thomaspsk/cjson5/actions/runs/50977986218), attempt 1, passed upload and all five binary-only architecture installation/semantic/async suites. All 26 advertised and independently downloaded hashes match the manifest; none are yanked. The description matches the approved README. Both rendered 0.1.7 tables/install examples and API/benchmark links were reviewed. |
| PyPI | [Promotion 50978911018](https://github.com/thomaspsk/cjson5/actions/runs/50978911018), attempt 1, passed verification, exact-artifact upload and all five production installation suites. The same saved build was promoted without rebuilding. All 26 [production files](https://pypi.org/project/cjson5/0.1.7/), advertised hashes and independently downloaded bytes match the original manifest; none are yanked. The actual page was reviewed with both benchmark tables showing 0.1.7 and the approved description. |
| Production approval | The existing `pypi` environment gate was approved under the maintainer's explicit release authorization after successful TestPyPI rehearsal, independent exact-file/README checks and production provenance verification. No protection settings were changed. |
| Provenance metadata | Both indexes provide provenance metadata for all 26 files. Publisher repository/workflow/environment and statement subject digests match the expected manifest. Independent cryptographic signature verification was not performed. |
| GitHub | [Stable release v0.1.7](https://github.com/thomaspsk/cjson5/releases/tag/v0.1.7) is public, non-draft and not a prerelease, with the original manifest attached. Its independently downloaded bytes match the validated original manifest. |

<a id="planned-stable-release--016"></a>

### Published stable release — 0.1.6

Acceptance evidence checked on 2026-12-21 UTC. The alias above preserves links
from the approved pre-publication README.

| Item | Observed result |
| --- | --- |
| Scope and authorization | Remove traversal restart and whole-graph conversion overhead, preserve callback safety and refresh the full README benchmarks. The maintainer explicitly requested CI fixes, merge when ready and release to PyPI. Codex performed the delegated self-review; no independent human review is claimed. |
| Review and source | [PR #53](https://github.com/thomaspsk/cjson5/pull/53) merged as `c75aa0587aac5c7173d4dd49e596a4e3e4828447` after [CI 50908223164](https://github.com/thomaspsk/cjson5/actions/runs/50908223164), attempt 2, passed all 32 checks at head `e8ca574ccbe6d5abbc9f34e26cf894a8e1da51a6`. No submitted reviews or inline review threads were present at inspection. [PR #54](https://github.com/thomaspsk/cjson5/pull/54) merged the verified package description after [maintenance CI 50913545860](https://github.com/thomaspsk/cjson5/actions/runs/50913545860). |
| Local verification | All 217 root tests passed on CPython 3.15.3 and 3.12.8; all 217 passed with an instrumented binding build. Native Clang ASan/UBSan passed, including 80,000 seeded parser cases. The shared verifier and release-documentation preflight passed native checks, benchmark smoke, archive/strict metadata validation and fresh wheel/source installs. The retained sdist README/PKG-INFO and wheel METADATA exactly match the approved 0.1.6 README after line-ending normalization. [Retained implementation evidence](../benchmarks/results/mixed-encoding-0.1.6-verification.json). |
| Benchmarks | [Matched mixed-graph results](benchmarking.md#016-mixed-graph-encoding) and the [full eight-library suite](benchmarking.md#016-candidate) retain actual source/build/harness identity. All 368 full-suite fingerprints match the historical 0.1.5 suite. Release docs do not change measured library/build/harness inputs. |
| Immutable tag and tagged build | Annotated `v0.1.6` object `a0503c07bbdb9770445905fa7c5f2f9fc3664328` identifies reviewed main commit `d19a0453c30f4688320b9ce789f0bd81b12c8117`, the PR #54 release-documentation merge. [Tagged build 50914215221](https://github.com/thomaspsk/cjson5/actions/runs/50914215221), attempt 1, passed all 32 checks, CPython 3.11–3.15 verification, native/binding sanitizers and all 25 tested portable wheels from one sdist. |
| Artifact and manifest | Immutable artifact `17487149188` contains 25 wheels, one sdist and the original [manifest.json](https://github.com/thomaspsk/cjson5/releases/download/v0.1.6/manifest.json). Manifest SHA-256: `97bee5a921329e31d63cd0945d39d643a159f977120b52f30230fe411599ba6e`. Provenance passed before download; ZIP SHA-256 `ab4c04de9c2a83dab985d4eecd98450ac52c1a2e71348357d609c30436f18aff` matches GitHub's artifact digest. Safe paths, complete matrix, metadata, license/dependency policy, all 26 file hashes and every approved README description passed validation. |
| TestPyPI | [Rehearsal 50916663442](https://github.com/thomaspsk/cjson5/actions/runs/50916663442), attempt 1, passed upload and all five binary-only architecture installation/semantic/async suites. All 26 advertised and independently downloaded hashes match the manifest; none are yanked. The description matches the approved README. Both rendered 0.1.6 tables/install examples and the API/benchmark links were reviewed. |
| PyPI | [Promotion 50917797648](https://github.com/thomaspsk/cjson5/actions/runs/50917797648), attempt 1, passed verification, exact-artifact upload and all five production installation suites. The same saved build was promoted without rebuilding. All 26 [production files](https://pypi.org/project/cjson5/0.1.6/), advertised hashes and independently downloaded bytes match the original manifest; none are yanked. The description matches the approved README; the actual page was reviewed with both benchmark tables showing 0.1.6. |
| Production approval | The existing `pypi` environment gate was approved under the maintainer's explicit release authorization after the successful TestPyPI rehearsal, independent exact-file/README checks and production provenance verification. No protection settings were changed. |
| Provenance metadata | Both indexes provide provenance metadata for all 26 files. Publisher repository/workflow/environment and statement subject digests match the expected manifest. Independent cryptographic signature verification was not performed. |
| GitHub | [Stable release v0.1.6](https://github.com/thomaspsk/cjson5/releases/tag/v0.1.6) is public, non-draft and not a prerelease, with the original manifest asset attached. Its independently downloaded bytes match the validated original manifest. |

Initial [PR CI 50908223164](https://github.com/thomaspsk/cjson5/actions/runs/50908223164),
attempt 1, failed because no hosted runner acquired the macOS arm64 wheel job
`157146242802`. It had runner ID 0 and no steps; GitHub's annotations explicitly
reported runner acquisition failure and macOS arm64 capacity constraints.
All 29 completed checks passed. A failed-jobs-only replay was requested without
source, workflow, timeout, platform or required-check changes. Attempt 2 passed all 32 checks, including all 25 tested wheels and the aggregate
CI check. No source or workflow fix was necessary.

<a id="planned-stable-release--015"></a>

### Published stable release — 0.1.5

Acceptance evidence checked on 2026-12-21 UTC. The alias above preserves links
from the approved pre-publication documentation.

| Item | Observed result |
| --- | --- |
| Scope and authorization | Optimize datetime/date formatting, UUID byte export/ASCII output and exact immutable timezone reuse; refresh all README benchmarks and enforce their freshness. The maintainer requested CI fixes, merge after green checks and release to PyPI. |
| Review and source | [PR #50](https://github.com/thomaspsk/cjson5/pull/50) merged as `89487a7d42760a8145de02fdb4f6d1a079b400fa` after [CI 50860295532](https://github.com/thomaspsk/cjson5/actions/runs/50860295532), attempt 2, passed all 32 checks at reviewed head `4ec3660c77f60f08b715e4d833380271706cad54`. No inline review threads or submitted reviews were present at merge. Codex self-reviewed; no independent human review is claimed. [PR #51](https://github.com/thomaspsk/cjson5/pull/51) merged the verified package description after green maintenance CI; the immutable tag source is recorded below. |
| Local verification | The 0.1.5 implementation passed 193 tests on CPython 3.15.3 and 3.12.8 and native/binding ASan/UBSan, including 80,000 seeded parser cases. README freshness follow-up passed the shared verifier with 203 tests; all ten README tests also passed on 3.12. Final release-documentation preflight on macOS arm64/CPython 3.15.3 passed all 203 tests, native checks, benchmark smoke, archive/strict metadata validation and fresh wheel/source installs. The retained sdist README/PKG-INFO and wheel METADATA exactly match the approved 0.1.5 README after line-ending normalization. |
| Benchmarks | Matched [native-type measurements](benchmarking.md#015-native-type-encoding) and [full eight-library suite](benchmarking.md#015-candidate) retain actual 0.1.5 source/build/harness identity. All 368 full-suite fingerprints match the historical 0.1.4 suite. Source/build/harness inputs remain unchanged by release docs. |
| Immutable tag and tagged build | Annotated `v0.1.5` object `6e9f008b7cae033f691ef32042840864779ddac6` identifies reviewed main commit `87c23c54216fe648ec5c8b8175e986e9e7d8e2c8`, the [PR #51](https://github.com/thomaspsk/cjson5/pull/51) release-documentation merge after [maintenance CI 50866920083](https://github.com/thomaspsk/cjson5/actions/runs/50866920083). [Tagged build 50867254505](https://github.com/thomaspsk/cjson5/actions/runs/50867254505), attempt 1, passed all 32 checks, CPython 3.11–3.15 verification, native/binding sanitizers and all 25 tested wheels from one sdist. |
| Artifact and manifest | Immutable artifact `17465439456` contains 25 wheels, one sdist and the original [manifest.json](https://github.com/thomaspsk/cjson5/releases/download/v0.1.5/manifest.json). Manifest SHA-256: `fc6a37ced8b3f941c20126fe7b5335cd5c17e98a245815298fdac7e840183600`. Provenance passed before download; ZIP SHA-256 `3c2e2419d117fe6963f0adb6dd4bac85d06b5760a26364d8e06c4f6118bfd643` matches GitHub's artifact digest. Safe paths, complete matrix, metadata, license/dependency policy, all 26 file hashes and every approved README description passed validation. |
| TestPyPI | [Rehearsal 50871200181](https://github.com/thomaspsk/cjson5/actions/runs/50871200181), attempt 2, passed upload and all five binary-only architecture installation/semantic/async suites. All 26 advertised and independently downloaded hashes match the manifest, none are yanked, and the description matches the approved README. Both rendered 0.1.5 benchmark tables and install examples were reviewed, and API/benchmark links verified. |
| PyPI | [Promotion 50874616583](https://github.com/thomaspsk/cjson5/actions/runs/50874616583), attempt 1, passed verification, upload and all five binary-only installation/semantic/async suites. The exact saved build was promoted without rebuilding. All 26 [production files](https://pypi.org/project/cjson5/0.1.5/), advertised hashes and independently downloaded bytes match the saved manifest; none are yanked. The description matches the approved README, and the actual production page was reviewed with both benchmark tables showing 0.1.5. |
| Production approval | The existing `pypi` environment gate was approved under the maintainer’s explicit release authorization after the successful TestPyPI rehearsal, exact-file/README verification and production provenance check. No protection settings were changed. |
| Provenance metadata | Both indexes provide provenance metadata for all 26 files. Publisher repository/workflow/environment and statement subject digests match the expected manifest. Independent cryptographic signature verification was not performed. |
| GitHub | [Stable release v0.1.5](https://github.com/thomaspsk/cjson5/releases/tag/v0.1.5) is public, non-draft and not a prerelease, with the original manifest asset attached. Its independently downloaded bytes match the validated original manifest. |

Initial PR [CI 50860295532](https://github.com/thomaspsk/cjson5/actions/runs/50860295532),
attempt 1, failed only because no hosted runner acquired the macOS/Python 3.13
job after multiple attempts. The job had runner ID 0 and no steps; GitHub's
annotations cited macOS arm64 capacity constraints. All other jobs passed.
A failed-jobs-only replay was requested without changing source, workflows,
timeouts, runner targets or required checks. Attempt 2 passed all 32 checks,
including the complete 25-wheel matrix and native/binding sanitizers.

TestPyPI rehearsal attempt 1 also encountered runner capacity: the final Apple
silicon index-install job had runner ID 0 and no steps, with the same hosted
runner acquisition/arm64 capacity annotations. Upload, verification and the
other four architecture suites passed. Only failed jobs were replayed; the
already-published TestPyPI files were not uploaded again or changed. Attempt 2
passed all five architecture installation suites.

The redundant post-merge main run `50866648712` was cancelled after its Git tree
was checked identical to the reviewed, green PR #50 tree. The final preparation
commit passed its main maintenance checks and complete tagged release build.
No PR preview artifacts were promoted. The release tag and distribution files
remain unchanged after publication.

<a id="planned-stable-release--014"></a>

### Published stable release — 0.1.4

Acceptance evidence checked on 2026-12-21 UTC. The alias above preserves links
from the approved pre-publication documentation.

| Item | Observed result |
| --- | --- |
| Scope | Keep plain graphs on callback-free traversal with unused native options; retain ASCII response strings in byte storage and bulk-copy unescaped runs. Public defaults, dependencies and runtime targets are unchanged. |
| Source and preparation | [PR #48](https://github.com/thomaspsk/cjson5/pull/48) merged as `a74fbc0a808471d2905c8f2b99cf3fc7f6824ede` after all 32 current-head checks passed in [CI 50695384871](https://github.com/thomaspsk/cjson5/actions/runs/50695384871). Its tree matches reviewed head `889b013bc8873131139337724df85ee80ba7d0fc`. |
| Review and authorization | The maintainer explicitly requested CI diagnosis/fixes, merge after green checks and release to PyPI. Codex performed local self-review; no independent human review is claimed. The existing production deployment gate was approved under that authorization after the complete TestPyPI rehearsal and exact-file/README verification, without changing protection settings. |
| CI diagnosis and local validation | Initial [CI 50693897705](https://github.com/thomaspsk/cjson5/actions/runs/50693897705) exposed a macOS/Python 3.13 helper-startup race in the native GIL/access-isolation test. The fix adds a readiness handshake and a larger bounded native window, retaining concurrent-progress and busy-access assertions. The case passed 20 repeated local runs; current-head and tagged CI passed the full matrix. The shared local verifier passed 184 tests, native checks, archive/metadata and fresh wheel/source installations; native parser/encoder and disposable Python bindings passed ASan/UBSan. Final preflight distributions embed the approved README exactly. |
| Benchmarks | Matched [response reports](benchmarking.md#014-response-encoding) retain baseline, flag-only and complete measurements. The [full eight-library 0.1.4 report](benchmarking.md#014-candidate) contains all 368 rows, five timing samples and three memory probes per row from source `15ff5c0`; all workload/output fingerprints match the preceding suite. |
| Immutable tag | Annotated `v0.1.4` object `21edf38ecdb0418fef936fbafe2605467e81cb93` identifies the merged source above. |
| Tagged build | [Build 50696462290](https://github.com/thomaspsk/cjson5/actions/runs/50696462290), attempt 1, passed all 32 checks, including CPython 3.11–3.15 verification, native/binding sanitizers and five wheel targets. All 25 portable wheels were built from one sdist and tested after installation. |
| Artifact and manifest | Immutable artifact `17395011405` contains 25 wheels, the sdist and [manifest.json](https://github.com/thomaspsk/cjson5/releases/download/v0.1.4/manifest.json). Manifest SHA-256: `cb0ae81a2941f70353d1c317089a573368d4c89297e94c1fed2a8e97d3ec675c`. Provenance was verified before download; the release ZIP digest, safe archive paths, complete matrix, license/dependency metadata and all 26 file hashes passed. All descriptions match the approved tagged README after line-ending normalization. The published GitHub manifest asset's downloaded bytes match the saved manifest. |
| TestPyPI | [Rehearsal 50697661521](https://github.com/thomaspsk/cjson5/actions/runs/50697661521), attempt 2, passed upload and all five binary-only installation/semantic/async suites on Python 3.12 for Linux x86-64/arm64, macOS Intel/Apple silicon and Windows x64. All 26 [index files](https://test.pypi.org/project/cjson5/0.1.4/), advertised hashes and independently downloaded bytes match the saved manifest; none are yanked. The rendered README, both benchmark tables, stable classifier and absolute API/performance/benchmark targets were reviewed. |
| PyPI | [Promotion 50698159177](https://github.com/thomaspsk/cjson5/actions/runs/50698159177), attempt 1, used the same saved build and artifact after the TestPyPI exact-hash check and production deployment approval. Upload and all five production installation/semantic/async suites passed. All 26 [production files](https://pypi.org/project/cjson5/0.1.4/), index hashes and independently downloaded bytes match the manifest; none are yanked. The production page was reviewed and the description matches the approved tagged README. |
| Provenance metadata | Both index pages report provenance metadata for all 26 files. Independent cryptographic signature verification was not performed. |
| GitHub | [Stable release v0.1.4](https://github.com/thomaspsk/cjson5/releases/tag/v0.1.4) is public, non-draft and not a prerelease, with the original manifest asset attached. |

Rehearsal attempt 1 stopped before upload on a TLS handshake timeout fetching
TestPyPI's OIDC audience. The version endpoint still returned 404, confirming
no partial upload, before a failed-jobs-only replay was requested. The build,
tag and distribution bytes were unchanged. The duplicate main CI run was
cancelled after confirming its identity, leaving the complete tagged build to
validate the release. PR preview artifacts supplied none of the published files.

This publication-status record changes repository documentation only. Uploaded
descriptions remain the approved pre-publication snapshot and link to this live
evidence. No artifact was rebuilt for promotion, no tag or uploaded file was
changed, and historical benchmark reports retain their original measurements.

### Published stable release — 0.1.3

Acceptance evidence checked on 2026-12-19 UTC.

| Item | Observed result |
| --- | --- |
| Scope | Lower temporary source-copy memory for synchronous unescaped Latin-1 decoding; APIs, grammar, limits and async ownership remain compatible. Current docs/benchmarks use the next intended release version rather than generic development labels. |
| Source and preparation | [PR #46](https://github.com/thomaspsk/cjson5/pull/46) merged as `0aac1c8997012763a007709194014577603cf971` after all 32 current-head checks passed in [CI 50523290416](https://github.com/thomaspsk/cjson5/actions/runs/50523290416). The merged tree equals reviewed head `ea30e43b5a544a416879ea5ebf09729b56d717e2`. |
| Review and authorization | The maintainer explicitly authorized merge after green CI and release to PyPI. Agent self-review and automated verification are recorded; no independent human review is claimed. The existing production reviewer gate was approved after the complete TestPyPI rehearsal passed, without changing protection settings. |
| Benchmarks and local checks | The [0.1.3 benchmark record](benchmarking.md#013-candidate) retains all 368 eight-library rows and a separate million-key object report from measured source `0ce22f8cc052ea76db4f1099b9fca83494f0ce8b`. The local verifier passed 180 tests, three native checks and fresh wheel/source installations. The unchanged native implementation passed native/binding ASan/UBSan, including 80,000 seeded parser cases and 127 library/bootstrap tests. |
| Immutable tag | Annotated `v0.1.3` object `6c25abed5b5728664c911b68bed6ddab002cde96` identifies commit `0aac1c8997012763a007709194014577603cf971`. |
| Tagged build | [Build 50524614508](https://github.com/thomaspsk/cjson5/actions/runs/50524614508), attempt 1, passed all 32 checks: CPython 3.11–3.15 verification, native/binding sanitizers and all five wheel targets. All 25 wheels were built from one sdist and tested after installation. |
| Artifact and manifest | Immutable artifact `17324736752` contains 25 wheels, the sdist and [manifest.json](https://github.com/thomaspsk/cjson5/releases/download/v0.1.3/manifest.json). Manifest SHA-256: `f95d54f1176e0d061ab40887ab3f5acbab24c8fac89569ffa6c9502372a175a6`. Provenance, complete matrix, license/dependency metadata and all 26 hashes passed. Every description matches the approved tagged README after line-ending normalization. |
| TestPyPI | [Rehearsal 50525880666](https://github.com/thomaspsk/cjson5/actions/runs/50525880666) passed upload and binary-only index installation/semantic/async tests on Python 3.12 across Linux x86-64/arm64, macOS Intel/Apple silicon and Windows x64. All 26 [index files](https://test.pypi.org/project/cjson5/0.1.3/), advertised hashes and independently downloaded bytes match the manifest; none are yanked. The rendered README, versioned benchmark tables and linked API/performance/benchmark pages were reviewed. |
| PyPI | [Promotion 50526262333](https://github.com/thomaspsk/cjson5/actions/runs/50526262333) passed using the same saved build and artifact, with production approval after rehearsal and identity verification. All five production installation/semantic/async suites passed. All 26 [production files](https://pypi.org/project/cjson5/0.1.3/), index hashes and independently downloaded bytes match the manifest; none are yanked. The production page was reviewed and its description matches the approved tagged README. |
| GitHub | [Stable release v0.1.3](https://github.com/thomaspsk/cjson5/releases/tag/v0.1.3) is published on the immutable tag, with the original manifest asset. |

The duplicate main-branch CI run was cancelled to avoid competing with the full
tagged build; it supplied none of the published files. Post-publication status
updates change repository docs only. The index descriptions remain the approved
pre-publication snapshot, linking to this live evidence; no uploaded file or tag
was changed and no old benchmark report was relabelled.

### Published stable release — 0.1.2

Acceptance evidence was checked on 2026-12-19 UTC.

| Item | Observed result |
| --- | --- |
| Scope | Service encoder/decoder improvements, opt-in common-type/strict-JSON APIs, direct bytes output, Unicode/call-overhead improvements and CPython 3.15 targets. Existing defaults remain compatible. |
| Source and preparation | [PR #42](https://github.com/thomaspsk/cjson5/pull/42) merged as `176232a195682ec68bfb574afa837cbb57550073` after all 32 checks passed in [CI 50411631485](https://github.com/thomaspsk/cjson5/actions/runs/50411631485). Release-doc [PR #43](https://github.com/thomaspsk/cjson5/pull/43) merged as `fa4abfad708b85880c4b51e41d932e4cde708ad5` after [CI 50413883191](https://github.com/thomaspsk/cjson5/actions/runs/50413883191). |
| Review and authorization | Codex GitHub review failed because the account's review quota was exhausted. The maintainer explicitly waived that requirement for these release PRs and authorized merging after green CI and releasing 0.1.2. Local self-review and automated checks are recorded; no independent human code review is claimed. The review policy itself was not changed. |
| Benchmarks and local checks | [Local validation](validation-0.1.2.md) records 178 Python tests, native checks, ASan/UBSan and 80,000 seeded JSON5/JSON cases. The final release-documentation preflight also passed the full verifier and fresh installs. The [benchmark guide](benchmarking.md#stable-012-development-build) retains all 368 rows and actual measured source `ca327d977cdd6dc9d821440ede29c058f54b420f`; library, build and harness inputs are unchanged at the tag. Historical results are not relabelled as published-wheel measurements. |
| Immutable tag | Annotated `v0.1.2` object `fae5d073db8881c9671098b6f033c1ca6311f540` identifies commit `fa4abfad708b85880c4b51e41d932e4cde708ad5`. |
| Tagged build | [Build 50413985642](https://github.com/thomaspsk/cjson5/actions/runs/50413985642), attempt 1, passed all 32 checks: CPython 3.11–3.15 verification, native/binding sanitizers and all five wheel targets. All 25 wheels were built from one sdist and tested after installation. |
| Artifact and manifest | Immutable artifact `17278634440` contains 25 wheels, one sdist and [manifest.json](https://github.com/thomaspsk/cjson5/releases/download/v0.1.2/manifest.json). Manifest SHA-256: `d1f3e83feb0be0f8eac149722848e83022e40dd3680ecbc410fa1a15dc0dbc01`. Provenance, complete matrix, metadata, both license notices and all 26 hashes passed. All descriptions match the approved README after Windows line-ending normalization. The downloaded GitHub manifest asset matches the saved manifest exactly. |
| TestPyPI | [Rehearsal 50415448273](https://github.com/thomaspsk/cjson5/actions/runs/50415448273), attempt 1, passed upload and binary-only index installations/semantic/async suites on Python 3.12 for Linux x86-64/arm64, macOS Intel/Apple silicon and Windows x64. All 26 [index files](https://test.pypi.org/project/cjson5/0.1.2/) and independently downloaded bytes match the manifest; none are yanked. |
| Visual-check waiver | The project HTML page presented a CAPTCHA, so its actual rendered description could not be reviewed. The maintainer explicitly waived that visual check and authorized production using verified metadata and hashes. The index description matches the approved README; absolute API/benchmark URL targets were verified through GitHub. No browser/CAPTCHA bypass or successful visual review is claimed. |
| PyPI | [Promotion 50417406175](https://github.com/thomaspsk/cjson5/actions/runs/50417406175), attempt 1, used the same build run and artifact ID. The production environment was approved under the maintainer's authorization after rehearsal and exact-file verification. Upload and all five binary-only installation/semantic/async suites passed. All 26 [production files](https://pypi.org/project/cjson5/0.1.2/), index hashes and independently downloaded bytes match the manifest; none are yanked. The version description matches the approved README. |
| Attestations | All 26 files on each index have provenance records identifying `thomaspsk/cjson5`, `publish.yml` and the matching `testpypi`/`pypi` environment. Every subject filename/digest matches the manifest. Publisher identity/subjects were checked; cryptographic signature verification was not performed. |
| GitHub | [Stable release v0.1.2](https://github.com/thomaspsk/cjson5/releases/tag/v0.1.2) is published on the immutable tag, with the manifest asset. It is neither a draft nor a prerelease. |

The redundant pre-release main CI run was cancelled to free capacity for the
complete tagged build. PR previews supplied none of the published files, and
no artifacts were rebuilt during promotion. Published metadata and the tag stay
immutable; this acceptance record is a later documentation-only update.

### Published stable release — 0.1.1

Stable acceptance evidence was checked on 2026-12-18 UTC.

| Item | Observed result |
| --- | --- |
| Acceptance and scope | The maintainer requested preparation and publication of the first full 0.1 release. Version 0.1.1 is the first production stable release; 0.1.0 remains an unpromoted TestPyPI rehearsal. Library sources, public signatures/defaults, runtime dependencies and target matrix remain unchanged from rc5. |
| Source and preparation | [PR #40](https://github.com/thomaspsk/cjson5/pull/40) merged as `aa84316b4a6e79feb7a480dcfc3e05248ce80a01` after all 28 current-head checks passed in [CI 50369121773](https://github.com/thomaspsk/cjson5/actions/runs/50369121773), attempt 2. Its tree exactly matches reviewed head `878266eb4a350408033dfc3d8d8f76dbf1f342a6`. A source diff against rc5 is empty for the library, build scripts/requirements, workflows and benchmark harness, apart from intentional project version/maturity metadata. |
| Review | GitHub Codex review could not run on the reviewed head because the review quota was exhausted. The maintainer explicitly authorized local Codex review in its place, merge after green CI and publication. Local self-review checked the diff, exact raw/retained measurements, package descriptions, absolute README URLs and unchanged library/build inputs; no further blocking issues were found. No independent human review is claimed. |
| Pre-release benchmarks | The clean isolated branch at `bfde40f9b7458734fadbd3210f7eeddaf310d6a1` was rebuilt and measured before merge: all 368 rows, five timing rounds and three memory probes per row passed. The [0.1.1 report](../benchmarks/results/development-0.1.1-2026-12-18.json) retains actual package/native/harness hashes, build-log digest and directly detected CPU/RAM. Later preparation commits change only docs/reports. The README uses this run for 0.1.1 and all seven references. Concurrent uncommitted work in the primary checkout was excluded through a separate worktree and environment. |
| Local verification | On macOS arm64 CPython 3.12.8, the final isolated shared verifier passed 149 Python tests, three native checks, archive/metadata and strict twine checks, plus fresh wheel/source installation suites. Printed imports identify the isolated facade and native extension. The retained sdist README/PKG-INFO and wheel METADATA match the approved README. Every repository link is absolute; local Markdown/fragment checks passed with zero errors. |
| Immutable tag | Annotated `v0.1.1` object `c930acefe7d1aa322089f73234428df11696e4fd` identifies the preparation merge commit above. Its tree matches the reviewed PR head. |
| Tagged build | [Build 50375016206](https://github.com/thomaspsk/cjson5/actions/runs/50375016206), attempt 1, passed all 28 checks: CPython 3.11–3.14 verification, native/binding sanitizers and all five portable wheel targets. All wheels were built from one sdist and tested after installation. |
| Artifact and manifest | Immutable artifact `17261969413` contains 20 wheels, one sdist and [manifest.json](https://github.com/thomaspsk/cjson5/releases/download/v0.1.1/manifest.json). Manifest SHA-256: `a891c3bb8b7fa9dd7a0629d38e41a4b4b7a0e3a6414449145bf4a46a936d0e70`. Provenance was checked before download. Complete matrix, safe archive paths, typing, both license notices, absence of runtime dependencies, stable metadata and all 21 file hashes passed. Every distribution description matches the approved README after normalizing Windows metadata line endings. The sdist includes the reviewed 0.1.1 benchmark report. |
| TestPyPI | [Rehearsal 50376958629](https://github.com/thomaspsk/cjson5/actions/runs/50376958629), attempt 2, passed publication and all five binary-only index-install/semantic/async suites on CPython 3.12. All 21 filenames/hashes and independently downloaded bytes match the saved manifest; none are yanked. Browser review confirmed the 0.1.1 table, stable classifier, license expression and provenance metadata for all 21 files. Opening the rendered benchmark and verification links loaded their correct GitHub documents, including the stable 0.1.1 benchmark section. |
| PyPI | [Promotion 50378303604](https://github.com/thomaspsk/cjson5/actions/runs/50378303604), attempt 2, used the same build/artifact after the TestPyPI exact-hash check passed. The existing `pypi` environment gate was approved under the maintainer's publication authorization; no settings were changed. All five binary-only index-install/semantic/async suites passed on CPython 3.12. All 21 filenames/hashes and independently downloaded file bytes match the saved manifest; none are yanked. Version-specific and default project descriptions match the approved README, and the public default page visibly selects stable 0.1.1 with provenance for all 21 files. |
| GitHub | [Stable release v0.1.1](https://github.com/thomaspsk/cjson5/releases/tag/v0.1.1) is public, non-draft, not a prerelease and marked latest. The attached manifest asset's SHA-256 matches the saved manifest above. |

PR CI attempt 1's macOS Python 3.12 job never acquired a hosted runner; GitHub
reported arm64 capacity constraints, runner ID 0 and zero steps. Rehearsal attempt
1's ARM64 checkout and promotion attempt 1's ARM64/Windows checkouts failed to
connect to GitHub (connection failures or HTTP 503), before Python setup,
installation or semantic tests. Failed-jobs-only replays were requested and
passed. The reviewed tag and distribution bytes remained unchanged. The duplicate
main CI run for the release merge was cancelled to free runner capacity. PR
preview artifacts supplied none of the published files. Attestation signature
verification was not performed independently.

### TestPyPI-only preparation — 0.1.0 (promotion stopped)

| Item | Observed result |
| --- | --- |
| Acceptance and scope | The maintainer requested preparation and publication of stable 0.1.0. Public signatures, defaults, library sources, runtime dependencies and target matrix remain unchanged from rc5; metadata now declares Production/Stable. No open issues were returned by the repository check. |
| Source and review | [PR #39](https://github.com/thomaspsk/cjson5/pull/39) merged as `092983f76255a26ac2d3a513be0284d8558bb071` after all 28 PR checks passed in [run 50355737322](https://github.com/thomaspsk/cjson5/actions/runs/50355737322). Local Codex self-review found no blocking issues; GitHub review quota was exhausted and the maintainer explicitly authorized the local-review exception and publication. The later browser rehearsal found the README-link defect described below. |
| Pre-release benchmarks | The clean preparation branch at `9c6c58893e9dbcab24f65de4d677cc027105f8f4` was rebuilt and measured: all 368 rows, five timing rounds and three memory probes per row passed. The [stable report](../benchmarks/results/development-0.1.0-2026-12-18.json) retains hashes and actual build identity; its packaged README used only 0.1.0 and seven references. CPU/RAM detection was sandbox-blocked and independently checked; raw fields remain null. |
| Local verification | Final shared verifier passed 149 Python tests, three native checks, archives/metadata, strict twine checks and both fresh wheel/source installation suites on macOS arm64 CPython 3.12.8. The retained sdist README/PKG-INFO and wheel METADATA exactly match the stable README; Production/Stable metadata passed. Local Markdown checks passed with zero errors. |
| Immutable tag and build | Annotated `v0.1.0` object `06d1a792c50396e15c75e58a1101ef9606ed2773` identifies the source above. [Build 50358659977](https://github.com/thomaspsk/cjson5/actions/runs/50358659977), attempt 3, passed all 28 checks. Attempts 1/2 never acquired a runner for macOS Python 3.11; GitHub confirmed arm64 capacity constraints, runner ID 0 and zero steps. Only failed jobs were rerun. Artifact `17254903877` remained unchanged. Manifest SHA-256 `85d3d82798a20224cbeb715376152e80b553f699df7d9b34fc455aad3c1a0ac7`; all 21 hashes, paths, metadata, exact README descriptions and strict twine checks passed. |
| TestPyPI | [Rehearsal 50365639868](https://github.com/thomaspsk/cjson5/actions/runs/50365639868) published all 21 exact files. All index hashes and independently downloaded bytes match the saved manifest; no files are yanked. The rendered stable classifier, licenses, table and provenance for all 21 files were visible, but opening the relative benchmark link returned HTTP 404. Linux x86-64/arm64, Intel macOS and Windows index suites passed; the queued macOS arm64 suite was cancelled after promotion was stopped, to free runner capacity. |
| PyPI and GitHub | Production promotion was never dispatched and no GitHub release notes were published. Preserve the tag and TestPyPI files; use new version 0.1.1 for corrected distributions. |

Published rc5 evidence was checked on 2026-12-18 UTC. Prior candidate evidence
retains its original inspection dates.

### Published candidate — 0.1.0rc5

| Item | Observed result |
| --- | --- |
| Source and preparation | [PR #37](https://github.com/thomaspsk/cjson5/pull/37) merged as `d13d98dc5fb7b7831124ef78e16815a1b67cba1c` after all 28 current-head CI checks passed in [run 50325511001](https://github.com/thomaspsk/cjson5/actions/runs/50325511001). Local verification passed 149 Python tests, three native checks, archive/metadata checks and fresh wheel/source installation suites. |
| Review | Local Codex review found no blocking issues; all README values match the raw rc5 report and measured library/build inputs are unchanged. GitHub's automated Codex review could not run because the account's review quota was exhausted. The maintainer explicitly authorized this agent to review, merge after green CI and publish rc5. No independent human review is claimed. |
| Pre-release benchmarks | The clean candidate branch at `e21735fbe56865f73804f39839a9cec24f55e80f` was rebuilt and measured before merge: all 368 rows, five timing rounds and three memory probes per row passed. The [reviewed report](../benchmarks/results/development-rc5-2026-12-18.json) identifies rc5 and retains package/native/build hashes. Later commits change docs/reports only. The README compares rc5 with the seven references, without older RC rows. |
| Immutable tag | Annotated `v0.1.0rc5` object `06660428ef11dfbe9cf5c09f82b76a07d9626ef0` identifies the preparation merge commit above. Its tree matches the reviewed PR head. |
| Tagged build | [Build 50327915874](https://github.com/thomaspsk/cjson5/actions/runs/50327915874), attempt 2, passed all 28 checks, including CPython 3.11–3.14 verification, native/binding sanitizers and all five wheel targets. |
| Artifact | Immutable ID `17240617713` contains 20 wheels, one sdist and the manifest. Manifest SHA-256 `0187e8c445d103ad6e0199a191f54e3aec69423090cf1b309f05e5038e53e945`. Provenance, complete matrix, archive paths, metadata, strict rendering and every file hash passed validation. Every distribution's description matches the approved rc5 README after normalizing Windows metadata line endings. The sdist includes the current benchmark docs/report. |
| TestPyPI | [Rehearsal 50332057936](https://github.com/thomaspsk/cjson5/actions/runs/50332057936), attempt 1, passed publication and all five binary-only index installation/semantic/async suites on CPython 3.12. All 21 index filenames and SHA-256 hashes match the saved manifest; none are yanked. The rendered README was inspected in a browser and shows the rc5-only eight-library table. |
| PyPI | [Promotion 50332710351](https://github.com/thomaspsk/cjson5/actions/runs/50332710351), attempt 1, used the same build and artifact after the TestPyPI rehearsal and production exact-hash check passed. The existing `pypi` environment gate was approved under the maintainer's authorization. All five binary-only installation/semantic/async suites passed. All 21 index filenames/hashes match the manifest, and all independently downloaded file bytes match those hashes; none are yanked. Both the version-specific and default project descriptions match the approved rc5 README. |
| GitHub | [Prerelease v0.1.0rc5](https://github.com/thomaspsk/cjson5/releases/tag/v0.1.0rc5) is published on the immutable tag. |

Attempt 1's macOS CPython 3.12 verification job never acquired a hosted runner;
GitHub reported macOS arm64 capacity constraints. Only the affected jobs were
rerun. The saved distribution artifact was retained unchanged; the successful
second attempt satisfied the complete build gate before any upload. The duplicate
main-branch CI run was cancelled to free capacity. PR preview artifacts supplied
none of the published files. Attestation signature verification was not performed.
The benchmark report retains its actual pre-merge measurement commit and build
identity; no measurements were relabelled after publication.

### Published candidate — 0.1.0rc4

| Item | Observed result |
| --- | --- |
| Source and preparation | Performance [PR #33](https://github.com/thomaspsk/cjson5/pull/33) merged as `81049c8a1a4b337b1505e1fd9719794fe6b64fcc`. Preparation [PR #34](https://github.com/thomaspsk/cjson5/pull/34) merged as `71bfb2c1af12fd1323fad401daa6faed5c8b9b8d`. Both passed all 28 PR CI checks. Local rc4 verification passed 143 Python tests, three native checks and fresh wheel/source installations. |
| Review | GitHub Codex review could not run because the account's code-review quota was exhausted. The maintainer explicitly authorized merging after green CI using local self-review. No independent human review is claimed. |
| Immutable tag | Annotated `v0.1.0rc4` tag object `b4cb0f7283dff483be2ac208e7ccd973998905c0` identifies the preparation merge commit above. |
| Tagged build | [Build 50244825020](https://github.com/thomaspsk/cjson5/actions/runs/50244825020) passed all 28 checks, including CPython 3.11–3.14 platform verification, sanitizers and all five wheel targets. |
| Artifact | Immutable ID `17204057732` contains 20 wheels, one sdist and the manifest. Manifest SHA-256 `2acb32cedbb50fc733e1972ad73bb2448a1fcf38779fcbc4e830e2552f42919a`. Complete matrix, metadata and every file hash passed validation. |
| TestPyPI | [Rehearsal 50246566650](https://github.com/thomaspsk/cjson5/actions/runs/50246566650) passed publication and binary-only installations with semantic/async tests on CPython 3.12 across all five targets. All 21 filenames and hashes match the saved manifest. |
| PyPI | [Promotion 50246950684](https://github.com/thomaspsk/cjson5/actions/runs/50246950684) passed using the same build and artifact. Production approval followed the successful rehearsal and exact-file comparison. All five binary-only installation suites passed. All 21 filenames and index hashes match the manifest, and independently downloaded production bytes match those hashes. No files are yanked. |
| GitHub | [Prerelease v0.1.0rc4](https://github.com/thomaspsk/cjson5/releases/tag/v0.1.0rc4) is published on the immutable tag. |

The duplicate main-branch CI run was cancelled to free hosted capacity. The
separate tagged build ran the complete required matrix. PR previews and the
cancelled main run supplied none of the published files. Attestation signature
verification was not performed during this release acceptance. Archived
performance measurements retain their original pre-release build identifiers.

### Published candidate — 0.1.0rc3

Evidence checked on 2026-12-16 UTC.

| Item | Observed result |
| --- | --- |
| Source and preparation | [PR #30](https://github.com/thomaspsk/cjson5/pull/30) merged as `a4817c500fe88877d2d0602b7328ac82cb8b55e2`. Its complete 28-check CI passed after macOS runner-capacity retries. Codex review completed without findings on preparation commit `1a562ac`. Local verification passed 124 Python tests, three native checks and fresh wheel/source installations. |
| Immutable tag | Annotated `v0.1.0rc3` tag object `1327dc7d9bcb7ae108c96bf82402f5cabd4d2734` identifies the same merged source commit. |
| Tagged build | [Build 49929903872](https://github.com/thomaspsk/cjson5/actions/runs/49929903872) passed all 28 checks, including CPython 3.11–3.14 platform verification, sanitizers and all five wheel targets. |
| Artifact | Immutable ID `17061476201` contains 20 wheels, one sdist and the manifest. Bundle SHA-256 `a0172d87d5ce5c16448dfca7cd6488d4e9db5f3275c2df57cc0ce40984b925d3`. Manifest SHA-256 `5f8a794ae059d1bf73d1f12768568cc424293eae871741b52b1f4f77a0b5de3e`. Local validation passed archive paths, complete matrix, metadata and all file hashes. |
| TestPyPI | [Rehearsal 49931336960](https://github.com/thomaspsk/cjson5/actions/runs/49931336960) passed publication and binary-only installations with semantic/async tests on CPython 3.12 across all five targets. All 21 index filenames and hashes match the saved manifest. |
| PyPI | [Promotion 49931749016](https://github.com/thomaspsk/cjson5/actions/runs/49931749016) passed using the same build ID and artifact ID. Production environment approval followed the successful rehearsal and exact-file comparison. All five binary-only installation checks passed. All 21 filenames and index hashes match the manifest, and independently downloaded production bytes match those hashes. No files are yanked. |
| GitHub | [Prerelease v0.1.0rc3](https://github.com/thomaspsk/cjson5/releases/tag/v0.1.0rc3) is published on the immutable tag. |

The duplicate main-branch CI run was cancelled to free hosted capacity. The
separate tagged build ran the complete required matrix. Neither PR previews
nor the cancelled main run supplied the published files. Attestation signature
verification was not performed during this release acceptance.

### Published candidate — 0.1.0rc2

| Item | Observed result or remaining gate |
| --- | --- |
| Version | The rc2 tagged `pyproject.toml` selects `0.1.0rc2`; its release metadata and package files retain that version. |
| Reviewed source | Preparation PR #22 was followed by the merged [security-hardening PR #23](https://github.com/thomaspsk/cjson5/pull/23). Its complete 27-check CI passed, and the reviewed file tree matches tagged main commit `c4482818718cc97e5fb7b24278ab3dad49efe08e`. |
| Preparation checks | Local package checks and the preparation PR's **CI** result establish readiness for review. PR/main bundles are previews and are not publishable release provenance. |
| Tag and release build | Annotated tag `v0.1.0rc2` (tag object `5af61cddf4ec64ec3d5fc5fb838cbfbc119920c2`) and successful [release build 49634482291](https://github.com/thomaspsk/cjson5/actions/runs/49634482291) identify commit `c4482818718cc97e5fb7b24278ab3dad49efe08e`. All 27 checks passed on attempt 4 after hosted macOS runner-capacity retries. |
| Artifact bundle | Immutable artifact ID `16929653443` contains 20 wheels, one sdist and `manifest.json`. Complete matrix, safe archive paths/types, version/license/dependency metadata and every SHA-256 hash pass validation. Manifest SHA-256: `55f383d219a1d0424d1ec138a44934c8f33ea4b07511f7702f5fe0739393e673`. |
| TestPyPI | [Candidate files](https://test.pypi.org/project/cjson5/0.1.0rc2/) include all 21 expected filenames with SHA-256 hashes identical to the release bundle; none are yanked. The same artifact ID was used for verification and publication in [run 49649115968](https://github.com/thomaspsk/cjson5/actions/runs/49649115968). All five binary-only index installs and semantic/async suites passed on CPython 3.12: Linux x86-64/arm64, macOS Intel/Apple silicon and Windows x64. |
| Attestations | All 21 files have provenance records on both indexes. Reviewed publisher claims identify GitHub repository `thomaspsk/cjson5`, workflow `publish.yml` and the matching environment (`testpypi` or `pypi`); every attestation subject name/digest matches the saved manifest. This inspection checks identity/subjects, not cryptographic signature verification. |
| Production PyPI | [Candidate 0.1.0rc2](https://pypi.org/project/cjson5/0.1.0rc2/) contains all 21 expected files. Filenames, index hashes and independently downloaded file bytes match the saved manifest; none are yanked. [Promotion 49689720070](https://github.com/thomaspsk/cjson5/actions/runs/49689720070), attempt 2, passed publication and binary-only installation/semantic checks on all five targets with CPython 3.12. Both verification and upload used original artifact ID `16929653443`; no rebuild occurred. |
| GitHub release | [Release v0.1.0rc2](https://github.com/thomaspsk/cjson5/releases/tag/v0.1.0rc2) is published as a prerelease on the existing immutable tag. The prior `rc1` draft remains unpublished. |
| Branch protection | Strict required checks select **CI** from GitHub Actions (app ID 15368). Pull requests remain required, with zero required approving reviews and no mandatory code-owner approval; administrators remain exempt. Codex review was a maintainer procedure at this stage; see the [current merge requirements](workflow.md#merge-requirements) for the policy now in effect. |
| Publishing protections | Active `v*` tag rules prevent updates/deletion. Both publishing environments allow `v*` tags; `pypi` requires a reviewer. Both trusted publishers worked for `rc2`. The maintainer configured the production publisher after attempt 1 returned `invalid-publisher`; the configured GitHub approval gate was applied before the successful retry. |

The tagged source includes PR #23's resource-limit and artifact-verification
hardening. An output limit can now stop snapshotting before later callbacks or
validation errors; public signatures/defaults remain unchanged. The tagged build,
TestPyPI rehearsal and exact-artifact production promotion are complete. [GitHub
prerelease notes](https://github.com/thomaspsk/cjson5/releases/tag/v0.1.0rc2) are
published; candidate feedback is the next stage.
Record each gate's actual commit/run/manifest rather than copying an earlier
candidate's results.

### Historical candidate: 0.1.0rc1

| Item | Recorded evidence |
| --- | --- |
| Saved build source | [Release build 49441537394](https://github.com/thomaspsk/cjson5/actions/runs/49441537394) succeeded for commit `0920e78b13f2a41af355869597f733de3c4d3b51`, including the runtime/platform matrix, sanitizers, all 20 wheels and collection. The saved manifest identifies this same commit. |
| Current tag mismatch | The current `v0.1.0rc1` tag resolves to `7f13dc219467a382d44ad53bee60380e15608ded`, which differs from the saved build/manifest source. The release verifier rejects this pairing; do not promote that bundle under the current tag or move the tag to repair it. |
| Artifact bytes | The downloaded `release-distributions` bundle still passes complete matrix/metadata validation as `0.1.0rc1`. All 21 filenames and SHA-256 hashes match TestPyPI. Byte integrity does not resolve the tag/source mismatch. |
| TestPyPI rehearsal | [Run 49469825168](https://github.com/thomaspsk/cjson5/actions/runs/49469825168) succeeded for the saved source, including upload and installed semantics on all five architecture targets with CPython 3.12. [The files](https://test.pypi.org/project/cjson5/0.1.0rc1/) remain historical rehearsal artifacts. |
| Integration repair | [Run 49488119414](https://github.com/thomaspsk/cjson5/actions/runs/49488119414) exposed pip's rejection of `PIP_BUILD_CONSTRAINT` with `--no-build-isolation`. The repaired checker now clears that setting for editable installs and enables it only for fresh isolated installs; regression coverage is included in `rc2`. |

Current CLI validation reads the version from `pyproject.toml`, so it expects
`rc4` artifacts. Reproducing the original `rc1` validation requires that saved
source/version context and manifest. Neither the prior build run ID nor its
TestPyPI installation results may be reused as `rc2` acceptance evidence.

The original implementation and preparation records remain in
[the implementation archive](history.md#release-preparation).
