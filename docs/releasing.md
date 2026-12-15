# PyPI rollout and release runbook

The implementation plan M0–M4 is complete. Release preparation adds the work
needed to distribute cjson5 publicly; it does not expand the parser or async API.
The first candidate remains `0.1.0rc1`, followed by `0.1.0` after feedback and
release validation. Publishing is an explicit maintainer action.

## Rollout

| Stage | Deliverable and exit criteria | Current status |
| --- | --- | --- |
| R0: repository readiness | User README, contribution/security guidance, changelog, authoritative metadata/version, license notices; local build and fresh wheel/source installation checks. | Implemented in release preparation; validation recorded below. |
| R1: release artifacts | Portable, tested wheels for the complete matrix; sdist; strict metadata/README checks; commit and SHA-256 manifest; green release build. | Complete tagged build passed, including all 20 wheels, source-install matrix, sanitizers and artifact manifest. See release evidence below. |
| R2: index rehearsal | PyPI/TestPyPI accounts and trusted publishers; publish the candidate to TestPyPI; successful binary-only index installs and semantics on every target architecture. | Complete: candidate uploaded, exact file/hash set verified and all five index-install jobs passed. |
| R3: public candidate | Promote the exact rehearsed artifacts to PyPI; verify index installs; publish release notes; collect real-user feedback. | Pending production promotion and public release notes. |
| R4: stable 0.1.0 | Resolve candidate bugs, review API/defaults and support evidence, rebuild under version 0.1.0, repeat the rehearsal and promote. | Pending candidate feedback. |

Use roughly one to two weeks of candidate feedback as a starting point, extending
it when bugs or missing platform evidence warrant it. A calendar date alone does
not establish readiness. Additional runtimes, true streaming, a CLI, class-based
stdlib compatibility and musl wheels remain separate follow-up designs.

## Initial distribution matrix

| Platform | Architecture | Wheel baseline |
| --- | --- | --- |
| Linux | x86-64 | manylinux_2_28 (glibc 2.28+) |
| Linux | arm64 / aarch64 | manylinux_2_28 (glibc 2.28+) |
| macOS | Apple silicon / arm64 | macOS 11+ |
| macOS | Intel / x86-64 | macOS 11+ |
| Windows | x64 / AMD64 | win_amd64 |

Each target builds GIL-enabled CPython 3.11, 3.12, 3.13 and 3.14: **20 wheels plus
one sdist**. cibuildwheel repairs Linux wheel dependencies/tags and runs all
semantic/async modules against each installed wheel. Native and binding sanitizer
checks and the existing source-install matrix also gate non-PR release builds.
The tagged release build has validated all targets below on TestPyPI; production
availability still requires PyPI promotion and index-install checks. The sdist requires a C++14 compiler and Python development headers.

The [M4 CI run](https://github.com/thomaspsk/cjson5/actions/runs/49432041822)
passed the existing Python 3.11–3.14 Linux x86-64/arm64, macOS arm64 and Windows
matrix plus native/binding sanitizers. Those runner-local wheels do not establish
manylinux or macOS Intel wheel compatibility. PyPy, free-threaded CPython,
subinterpreters, abi3, Windows arm64 and 32-bit platforms are outside this rollout.

## One-time maintainer setup

TestPyPI setup and publication are complete. The `pypi` and `testpypi` GitHub
environments exist with release-tag restrictions; `pypi` requires maintainer
approval. The production PyPI project is not yet published. See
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

## Prepare the candidate

`project.version` in [pyproject.toml](../pyproject.toml) is authoritative.
`setup.py` only defines the native extension and compiler options. Tests and
release tools read the version without importing cjson5 during a build.
The SPDX expression describes the existing CC0 project dedication and bundled
Unicode License v3 data; both original license notices remain included.

1. Merge release preparation and any candidate fixes into `main`. Update
   [CHANGELOG.md](../CHANGELOG.md), the README release status and this runbook's
   evidence. Keep the candidate version until there is a reason to increment it.
2. Follow [verification setup](verification.md#setup), then retain the checked
   artifacts in a new or empty output directory:

   ```sh
   python tools/verify.py --output-dir /tmp/cjson5-release
   ```

3. Review the green aggregate **CI** check, including its distribution builds.
   PR artifacts are previews and cannot be published. Build failures must be resolved rather
   than silently removing a platform or Python version from the advertised matrix.
4. For a new candidate, create an immutable tag matching its version on the
   reviewed main commit and push it. `v0.1.0rc1` already identifies commit
   `0920e78b13f2a41af355869597f733de3c4d3b51`; do not move it to include later
   cleanup. Pushing a new tag starts [wheels.yml](../.github/workflows/wheels.yml),
   which calls the same complete CI workflow and builds all wheels from one
   sdist. A manual run on the same commit is also supported. Creating a tag does not upload to either package index.
5. Record the successful run ID, commit, matrix results and downloadable
   `release-distributions` artifact. It contains `dist/` and `manifest.json`.
   The manifest records the version, full commit and SHA-256 of all 21 files.
   Metadata, typing, native extension and both license notices are checked.

The build uses [cibuildwheel](https://cibuildwheel.pypa.io/en/stable/ci-services/)
4.3.5. Its selection and baselines live in pyproject.toml; the runner/architecture
matrix lives in [distributions.yml](../.github/workflows/distributions.yml), and
the expected complete set lives in [check_release.py](../tools/check_release.py). Update all three together when
intentionally changing the distribution matrix.

## Rehearse on TestPyPI

Run **Publish reviewed distributions** ([publish.yml](../.github/workflows/publish.yml))
using the release tag as the selected ref. Set `index=testpypi` and
`build_run_id` to the successful wheels run. For example, after merging the
workflow and creating the tag:

```sh
gh workflow run publish.yml --ref v0.1.0rc1 -f index=testpypi -f build_run_id=RUN_ID
```

The workflow rejects untagged refs, tags outside main history, unsuccessful or
PR builds, other build workflows, commit/version mismatches, missing targets,
runtime dependencies and altered hashes. The publishing job downloads artifacts
without checking out or executing package source and has the OIDC permission.

After upload, the workflow installs the exact candidate with `--only-binary=:all:`
and `--no-deps` from TestPyPI on all five architecture targets using Python 3.12.
It retries briefly for index propagation, verifies installed metadata/imports,
then runs the full semantic/async modules. The release build already tested all
four Python versions. Review the TestPyPI description, file list, license metadata
and attestations and require a green publishing/smoke run before promotion.

No extra package index is used: cjson5 has no runtime dependencies, so there is
no reason to mix TestPyPI and production dependency resolution.

## Publish to PyPI

Dispatch the same workflow on the same tag with `index=pypi` and the **same
build run ID**. The verifier requires TestPyPI's complete file names and hashes
to match the saved artifact before the production job can run. Review the
TestPyPI smoke results and the production environment deployment, then approve
publication. The exact files are promoted; nothing is rebuilt.

```sh
gh workflow run publish.yml --ref v0.1.0rc1 -f index=pypi -f build_run_id=RUN_ID
```

After the five production index-install jobs pass, publish GitHub release notes
from the changelog, marking `0.1.0rc1` as a prerelease. Add the final PyPI install
command/link and actual support evidence to the README. Announce the candidate
and ask for installation, compatibility and API feedback before `0.1.0`.

For `0.1.0`, change `project.version`, update the changelog/README, tag a new
reviewed commit and repeat this process. A final release has new metadata and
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

Checked on 2026-12-15 through GitHub's API and the package indexes:

| Item | Observed result |
| --- | --- |
| Candidate identity | `0.1.0rc1`, tag `v0.1.0rc1`, commit `0920e78b13f2a41af355869597f733de3c4d3b51`. Release preparation was merged in [PR #13](https://github.com/thomaspsk/cjson5/pull/13). |
| Tagged build | [Run 49441537394](https://github.com/thomaspsk/cjson5/actions/runs/49441537394) succeeded: all 16 source-install/runtime jobs, native/binding sanitizers, five wheel-build jobs and final collection. |
| Artifact bundle | The run's `release-distributions` artifact contains 20 wheels, one sdist and `manifest.json`. The complete bundle passes `tools/check_release.py`; every filename and SHA-256 matches TestPyPI. |
| TestPyPI rehearsal | [Run 49469825168](https://github.com/thomaspsk/cjson5/actions/runs/49469825168) succeeded, including upload and installed semantics on all five architecture targets using CPython 3.12. [Candidate files](https://test.pypi.org/project/cjson5/0.1.0rc1/) are available for testing. |
| Production PyPI | The public project JSON endpoint returns HTTP 404; no production publication is established. |
| GitHub release | `v0.1.0rc1` has an unpublished draft prerelease. |
| Release protections | Active tag rules prevent updates/deletion of `v*`. Both publishing environments allow only `v*` tags; `pypi` requires the maintainer reviewer. Successful TestPyPI publication establishes that its trusted publisher works. Production trusted-publisher account configuration has not been independently inspected. |
| Main branch protections | One approving review is required, with code-owner review enabled. Strict status checks are enabled but the required check list is empty; administrators are exempt. Select the aggregate **CI** check described in [verification](verification.md) once the unified workflow has run successfully. |
| Integration failure and repair | [Run 49488119414](https://github.com/thomaspsk/cjson5/actions/runs/49488119414) at `fd52366` failed during editable installation because pip rejects `PIP_BUILD_CONSTRAINT` with `--no-build-isolation`. This is later than the successful candidate build. The shared checker now clears that setting for editable installation and enables it only for fresh isolated distribution installs; a regression test covers an inherited setting. Local verification with pip 26.3.1 passes. Review current-head remote checks separately. |

To recheck the reviewed candidate without rebuilding it, download the retained
bundle and run:

```sh
gh run download 49441537394 -n release-distributions -D /tmp/cjson5-reviewed-rc1
python tools/check_release.py /tmp/cjson5-reviewed-rc1/dist --tag v0.1.0rc1 --commit 0920e78b13f2a41af355869597f733de3c4d3b51 --manifest /tmp/cjson5-reviewed-rc1/manifest.json --testpypi
```

Outstanding release work is production publisher verification/promotion, PyPI
index-install checks, public GitHub release notes and candidate feedback. Use
build run **49441537394** for any promotion of these exact candidate files.
Later repository cleanup does not change the already tagged artifacts. If a new
candidate is needed, choose a new version and repeat the release gates.

Original local preparation evidence remains in
[the implementation archive](history.md#release-preparation). No production
upload, tag change or release announcement is performed by this housekeeping.
