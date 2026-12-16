# Development status

The synchronous and asyncio APIs are implemented through milestones M0–M4.
[API semantics](api.md) define supported behavior;
[requirements](../requirements.md) record scope and requirement IDs;
[architecture](../architecture.md) describes source ownership and execution.

For setup and checks, use [verification](verification.md). For contribution and
review steps, use [workflow](workflow.md). Historical commands and test counts
are retained in [the implementation archive](history.md); they are not the
current development procedure or evidence for a later commit.

## Implementation and coverage

| Area | Implementation | Acceptance evidence |
| --- | --- | --- |
| Build and imports (M0) | Setuptools builds the `cjson5._core` extension under the Python facade; CMake tests the independent C++14 core. | `tests/test_bootstrap.py`, `tests/test_verification.py`; fresh wheel/source installation checks. |
| Decode (M1) | Full JSON5 grammar, compact postorder storage with in-place unescaping, direct sync conversion of common objects and numbers, hooks, Unicode, diagnostics and limits. | `tests/test_cjson5.py`, `tests/test_decoder.py`, `tests/native/test_parser.cpp`. |
| Encode and streams (M2) | Direct native snapshots for common sync inputs, general Python snapshots, shared rendering, formatting, callbacks, limits and streams. | `tests/test_encoder.py`, `tests/test_streams.py`, `tests/native/test_encoder.cpp`. |
| Asyncio (M3) | Cooperative Python conversion, native workers, cancellation and async streams. | `tests/test_async.py`; phase heartbeat, cancellation, concurrency, hook context and worker cleanup checks. |
| Performance (M4) | Reproducible throughput, latency and storage measurements; measured integer snapshot optimization; optional versioned cross-library comparisons. | [Performance record](performance.md), [benchmark tracking](benchmarking.md), committed reports and `tests/test_benchmarks.py` (corpus/version evidence, comparisons and smoke; no timing gates). |
| Distribution | Metadata, typing, licenses, complete wheel matrix and artifact provenance. | `tests/test_release.py`, archive validation, installed semantic tests and [release evidence](releasing.md#release-evidence). |

Run root-based unittest discovery through the shared verifier once the extension
is built. Confirm both facade and native import paths in its output. Tests and
historical reports do not establish support for an untested runtime or platform.

## Known limits and follow-up work

- Calls buffer complete documents. Input graphs, snapshots, native arenas and
  output can coexist; size caps are not total-memory budgets.
- Sorting, hashing, scalar conversions, allocations, cleanup and synchronous
  callbacks can delay the event loop. Async APIs are cooperatively responsive,
  with no real-time latency guarantee.
- Comments, original formatting and numeric spellings are not preserved.
- Class-based stdlib compatibility, true streaming, a CLI, PyPy, free-threaded
  CPython and subinterpreters require separate designs and validation.
- Bounded seeded fuzzing and ASan/UBSan cover native error paths and lifetimes;
  they are not an exhaustive allocation-failure or security audit.

Track scoped follow-up work in issues. New features should reference relevant
requirement IDs and meaningful accepted/rejected cases. Consult the archived
[coverage matrix](history.md#acceptance-coverage) and
[differential/fuzz guidance](history.md#differential-tests-fuzzing-and-benchmarks)
when extending syntax or conversion behavior.

## M3 implementation

The current async execution and cancellation contract is in
[the API reference](api.md#async-execution-and-cancellation).
The [M3 implementation record](history.md#m3-implementation) and
[local validation record](history.md#m3-local-validation-record) preserve the
original phase measurements, lifetime checks and sanitizer setup.

### M3 local validation record

See [the archived M3 record](history.md#m3-local-validation-record).
Use [current sanitizer instructions](verification.md#additional-checks-by-change)
for new work.

## Release preparation

Current artifact, index and repository-setting evidence belongs in
[the release runbook](releasing.md#release-evidence). The
[original preparation record](history.md#release-preparation) documents the
implementation and checks performed for PR #13.
