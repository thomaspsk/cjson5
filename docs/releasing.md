# PyPI rollout and release runbook

The implementation plan M0–M4 is complete. Release preparation adds the work
needed to distribute cjson5 publicly; it does not expand the parser or async API.
The first candidate remains `0.1.0rc1`, followed by `0.1.0` after feedback and
release validation. Publishing is an explicit maintainer action.

## Rollout

| Stage | Deliverable and exit criteria | Current status |
| --- | --- | --- |
| R0: repository readiness | User README, contribution/security guidance, changelog, authoritative metadata/version, license notices; local build and fresh wheel/source installation checks. | Implemented in release preparation; validation recorded below. |
| R1: release artifacts | Portable, tested wheels for the complete matrix; sdist; strict metadata/README checks; commit and SHA-256 manifest; green release build. | All 20 preview wheels built/tested; complete-set validator checked against real artifacts. See PR checks for the final bundle gate. |
| R2: index rehearsal | PyPI/TestPyPI accounts and trusted publishers; publish the candidate to TestPyPI; successful binary-only index installs and semantics on every target architecture. | Account setup and first TestPyPI publication pending. |
| R3: public candidate | Promote the exact rehearsed artifacts to PyPI; verify index installs; publish release notes; collect real-user feedback. | Pending R1/R2. |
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
No new runtime support is claimed by configuring a job. macOS Intel and portable
wheel baselines need their first successful release run before availability is
advertised. The sdist requires a C++14 compiler and Python development headers.

The [M4 CI run](https://github.com/thomaspsk/cjson5/actions/runs/49432041822)
passed the existing Python 3.11–3.14 Linux x86-64/arm64, macOS arm64 and Windows
matrix plus native/binding sanitizers. Those runner-local wheels do not establish
manylinux or macOS Intel wheel compatibility. PyPy, free-threaded CPython,
subinterpreters, abi3, Windows arm64 and 32-bit platforms are outside this rollout.

## One-time maintainer setup

The maintainer confirmed this is a new project. Public JSON endpoints returned
404 for `cjson5` on both PyPI and TestPyPI during preparation; that does not reserve
the name or guarantee that registration will accept it.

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
2. Run local verification from an empty artifact output directory:

   ```sh
   python -m pip install -e . build twine
   python -c 'import cjson5; from cjson5 import _core; print(cjson5.__file__); print(_core.__file__)'
   python -m unittest discover -s tests -v
   python -m build --outdir /tmp/cjson5-release
   python -m twine check --strict /tmp/cjson5-release/*
   python tools/check_archives.py /tmp/cjson5-release
   python tools/test_distributions.py /tmp/cjson5-release
   ```

3. Review green PR checks, including **Build release distributions**. PR artifacts
   are previews and cannot be published. Build failures must be resolved rather
   than silently removing a platform or Python version from the advertised matrix.
4. Create the immutable tag `v0.1.0rc1` on the reviewed main commit and push it.
   This starts [wheels.yml](../.github/workflows/wheels.yml), which runs the full
   CI gates and builds all wheels from one sdist. A manual run on the same commit
   is also supported. Creating a tag does not upload to either package index.
5. Record the successful run ID, commit, matrix results and downloadable
   `release-distributions` artifact. It contains `dist/` and `manifest.json`.
   The manifest records the version, full commit and SHA-256 of all 21 files.
   Metadata, typing, native extension and both license notices are checked.

The build uses [cibuildwheel](https://cibuildwheel.pypa.io/en/stable/ci-services/)
4.3.5. Its selection and baselines live in pyproject.toml; the runner/architecture
matrix lives in wheels.yml and the expected complete set in
[check_release.py](../tools/check_release.py). Update all three together when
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

## Preparation evidence

Repository changes and local verification are recorded in
[development](development.md#release-preparation) and proposed in
[draft PR #13](https://github.com/thomaspsk/cjson5/pull/13). Its first compatibility
run passed all 16 runtime/platform jobs and sanitizers. The
[wheel preview](https://github.com/thomaspsk/cjson5/actions/runs/49437624024)
built and tested all 20 wheels across all five targets. Apple silicon uses the
repository's already exercised `macos-latest` runner with a macOS 11 deployment
target. The collector identified auditwheel's additional compatible glibc tags;
the revised validator accepts those while requiring the chosen 2.28 baseline,
rejecting newer/inconsistent tags, and passes the complete downloaded 21-file
artifact set. The latest PR checks cover this correction and bundle assembly;
require them to pass before R1 is signed off.

Account configuration, index uploads and release announcements remain outstanding.
No publication has been performed during preparation.
