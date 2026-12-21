---
name: how-to-implement
description: Implement a focused cjson5 fix or feature while preserving JSON5 grammar, Python/native ownership and shared sync/async policies.
---

# Implement a cjson5 change

Use the request/issue acceptance criteria and
[contribution workflow](../../../docs/workflow.md). Read
[AGENTS.md](../../../AGENTS.md), inspect the affected code and preserve unrelated
changes. Work on a focused branch; use `codex/` for agent-created branches.

Reproduce behavior changes with meaningful acceptance/failure cases. Match the
[API contract](../../../docs/api.md) and requirement IDs. Keep the C++14 core
Python-independent, conversions in the binding and shared options/hooks between
sync and async. Changes to bounds, ownership, GIL, cancellation or exception
paths require the corresponding cleanup/concurrency and sanitizer evidence.
Use the root guidance for the complete coding constraints.

Update the document that owns each changed fact, linking elsewhere. Avoid new
runtime dependencies, license changes or wider platform claims as incidental
cleanup. Follow [verification](../../../docs/verification.md); diagnose failures
before claiming the change works.

For version/performance preparation, refresh the README's full eight-library
comparison for `project.version`, even when adding a focused benchmark section.
Follow [benchmark versioning](../../../docs/benchmarking.md#benchmark-the-upcoming-release),
regenerate via `python tools/update_readme.py --report benchmarks/results/REPORT.json`,
and run `python tools/update_readme.py --check` before committing. Keep old
comparisons in history and distinguish candidate status from published installs.

Deliver a focused diff and a short report of behavior, checks/results and pending
risks. Use the PR template if opening a PR, defaulting to draft. A local task does
not itself authorize publication or changes to remote repository settings.
