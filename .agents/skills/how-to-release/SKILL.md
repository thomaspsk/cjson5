---
name: how-to-release
description: Prepare and validate a cjson5 package release using the existing wheel, TestPyPI and exact-artifact PyPI promotion runbook.
---

# Prepare and validate a cjson5 release

Read [docs/releasing.md](../../../docs/releasing.md), the authoritative runbook
for versioning, environments, artifact identity, index publication and recovery.
Do not duplicate its commands with a second publishing path. Read
[verification](../../../docs/verification.md) for current local setup/checks.

Use the next intended release version for current docs and benchmark labels,
including the planned `v<version>` tag; do not use a generic "development" or
"Unreleased" label. Set `project.version` before measuring and rerun old-version
benchmarks instead of changing their recorded version. Keep publication pending.

Before tagging or building, update the README, changelog and current release docs
to match `project.version`, including the build/tag name, RC designation and all
PyPI/TestPyPI install examples. Preserve historical versioned evidence and mark
new validation/publication results pending. Benchmark the upcoming version from
the development/release-preparation branch before merging: rebuild locally,
retain its commit/build identity and measured reports, and update the README and
current benchmark docs in that same PR. The README compares only the upcoming release version
with the reference libraries; keep comparisons with older RCs in benchmark
history. Do not wait for a PyPI download after
publication or relabel an older report. Rerun if measured code or build inputs
change; documentation-only follow-ups can retain the recorded measurement commit.
Regenerate the README's full comparison using
`python tools/update_readme.py --report benchmarks/results/REPORT.json` and pass
`python tools/update_readme.py --check`; a focused benchmark section alone is
incomplete. The shared verifier and maintenance CI check this without timing runs.
Check that the built sdist/wheel
metadata contains the approved README before uploading; edits on main after a
build do not update PyPI. Follow the runbook's
[documentation preflight](../../../docs/releasing.md#documentation-preflight).

For preparation, verify metadata/changelog/docs, run local checks, inspect the
actual portable-wheel CI and record the source commit, version, successful build
run and manifest. Report missing account/environment access explicitly. This is
a library: there is no staging/UAT service to deploy or sign off.

For an explicitly authorized publication, follow the runbook's immutable tag,
TestPyPI rehearsal, index installation checks and exact-hash PyPI promotion.
Use existing authorization; if publication is outside the task, finish a
reviewable candidate and ask about that concrete external action. The skill
does not itself authorize pushing tags, dispatching uploads or changing settings.

Deliver actual acceptance evidence: version/commit, artifact manifest and run
links, tested Python/platforms, fresh installation/semantic results, maintainer
acceptance and remaining blockers. Ordinary PRs use local/CI package validation
without an upload. For a broken published release, use the runbook's recovery
procedure; never reuse a published filename/version or move a release tag.
