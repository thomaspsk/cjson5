---
name: how-to-release
description: Prepare and validate a cjson5 package release using the existing wheel, TestPyPI and exact-artifact PyPI promotion runbook.
---

# Prepare and validate a cjson5 release

Read [docs/releasing.md](../../../docs/releasing.md), the authoritative runbook
for versioning, environments, artifact identity, index publication and recovery.
Do not duplicate its commands with a second publishing path. Read
[verification](../../../docs/verification.md) for current local setup/checks.

Before tagging or building, update the README, changelog and current release docs
to match `project.version`, including the build/tag name, RC designation and all
PyPI/TestPyPI install examples. Preserve historical versioned evidence and mark
new validation/publication results pending. Check that the built sdist/wheel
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
