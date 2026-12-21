---
name: how-to-review
description: Review a cjson5 diff for observable defects, native safety, async semantics, API compatibility and sufficient verification before maintainer merge.
---

# Review a cjson5 change

Read [AGENTS.md](../../../AGENTS.md), the issue/request and the actual diff. Trace
changed behavior in its callers/tests; use [API semantics](../../../docs/api.md)
as the behavioral contract. Focus on defects and missing acceptance evidence.

Check relevant risks:

- Grammar and Unicode/numeric behavior, complete input consumption and limits.
- Explicit lengths/bounds, RAII references, partial-result cleanup, caught C++
  exceptions and native-only GIL release.
- Sync/async policy parity; callback thread/context; cancellation, worker-buffer
  lifetime and backpressure when those paths change.
- Packaging metadata, artifacts, typing and license notices for distribution work.
- Docs matching implementation; meaningful failure tests; accurate CI and AI
  disclosure in the PR template. No secrets or private input in artifacts.
- For version/performance preparation, the README's full comparison measures
  `project.version`, uses a fresh full-suite report and passes
  `python tools/update_readme.py --check`; a focused benchmark alone is incomplete.

Select checks using [verification](../../../docs/verification.md). Do not require
new runtime tests for prose-only changes or invent unrelated process gates.
Report actionable findings with file/line, trigger, impact and evidence, highest
severity first. If no findings, state that with verification limits. For a
self-review, label it honestly; it is not independent human approval.

Deliver findings and merge considerations; the maintainer decides whether to
merge. After fixes, review the resulting diff and relevant current-head checks.
