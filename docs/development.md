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
| Decode (M1) | Full JSON5 grammar, opt-in strict JSON syntax, [compact storage](benchmarking.md#decoder-speed-and-memory), [fewer ASCII copies](benchmarking.md#decoder-memory-use), width-aware compact storage, vectorizable unescaped wide scans, bounded escaped plain runs, ASCII escape proofs, in-place unescaping, lazy default policies, hooks, Unicode, diagnostics and limits. | `tests/test_cjson5.py`, `tests/test_decoder.py`, `tests/native/test_parser.cpp`, `tests/test_service_options.py`, `tests/test_unicode_calls.py`, `tests/test_decoding_strings.py`. |
| Encode and streams (M2) | Compact native tokens for common sync inputs and default replacements, opt-in datetime/date/UUID/dataclass conversions with native sync field traversal, extended keys, UTF-8 bytes output, general Python snapshots, shared formatting, limits and streams. | `tests/test_encoder.py`, `tests/test_service_options.py`, `tests/test_service_gaps.py`, `tests/test_native_formatting.py`, `tests/test_mixed_encoding.py`, `tests/test_baseline_encoding.py`, `tests/test_unicode_encoding.py`, `tests/test_streams.py`, `tests/native/test_encoder.cpp`. |
| Asyncio (M3) | Cooperative Python conversion, native workers, cancellation and async streams. | `tests/test_async.py`; phase heartbeat, cancellation, concurrency, hook context and worker cleanup checks. |
| Performance (M4) | [Timing, peak process memory and retained result size](benchmarking.md#memory-kept-by-the-result) across eight libraries. | [Performance record](performance.md), [benchmark tracking](benchmarking.md), archived reports and `tests/test_benchmarks.py` (wheel identity, measurement and comparison checks). |
| Distribution | Metadata, typing, licenses, complete wheel matrix and artifact provenance. | `tests/test_release.py`, archive validation, installed semantic tests and [release evidence](releasing.md#release-evidence). |

Run root-based unittest discovery through the shared verifier once the extension
is built. Confirm both facade and native import paths in its output. Tests and
historical reports do not establish support for an untested runtime or platform.

## Known limits and follow-up work

- Released **0.1.13** (tag `v0.1.13`) fuses the default encoding path behind a size gate:
  small builtin-shaped documents render in one native pass; larger documents and
  walker rejections keep the unchanged two-stage path, retaining GIL release.
  Output stays byte-identical to 0.1.12 (42/42 differential probe). All 252 tests
  passed on CPython 3.15.3; the tagged 25-wheel/sdist build and both
  five-architecture index installation suites passed; see
  [release evidence](releasing.md#published-stable-release--0113).
- Released **0.1.12** (tag `v0.1.12`) moves the malformed-document error
  scan to C-level counting and searches; malformed-body decode errors no longer
  pay a per-character Python loop. Error values, coordinates and messages are
  unchanged (157,336 exhaustive/randomized comparisons, zero mismatches);
  encoding detection, strict scalar validation, hooks and async policies remain
  unchanged. Unescaped Unicode, tiny calls, byte normalization and encoder costs
  remain. All 251 tests passed on CPython 3.15.3; the tagged 25-wheel/sdist
  build and both five-architecture index installation suites passed; see
  [release evidence](releasing.md#published-stable-release--0112).
- Released **0.1.11** (tag `v0.1.11`) optimizes plain-run scanning
  within escaped strings and proves ASCII escapes before direct construction.
  See the [plan](decoder-0.1.11-plan.md),
  [phase profiles and focused benchmarks](benchmarking.md#0111-decoding-strings)
  and [full comparison](benchmarking.md#0111-candidate). Encoding detection,
  strict scalar validation, hooks and async policies remain unchanged.
  Unescaped Unicode, tiny calls, byte normalization and encoder costs remain.
  All 246 tests passed on CPython 3.15.3 and 3.11.5 and in the instrumented 3.15
  binding build. The shared verifier, fresh wheel/source installs, native
  ASan/UBSan and 36,176 unchanged differential observations passed; see the
  [local evidence](../benchmarks/results/decoding-strings-0.1.11-verification.json).
  The tagged 25-wheel/sdist build and both five-architecture index installation
  suites passed; see [release evidence](releasing.md#published-stable-release--0111).

- Released **0.1.10** (tag `v0.1.10`) normalizes
  malformed binary input to JSON5DecodeError and validates strict-mode string/key
  scalar values before hooks. The [API contract](api.md#strict-json-decoding)
  records the compatibility change and diagnostic representation.
  All 241 tests passed on CPython 3.15.3 and 3.11.5, including an instrumented
  binding build on 3.15.3. Fresh wheel/source installs, native ASan/UBSan and the
  full eight-library comparison passed; see the
  [local evidence](../benchmarks/results/decoding-correctness-0.1.10-verification.json).
  The tagged matrix and both index installation suites passed; see
  [release evidence](releasing.md#published-stable-release--0110).

- Released **0.1.9** (tag `v0.1.9`) optimizes decoding construction and parser
  dispatch. Its [measurements](benchmarking.md#019-decoding) and
  [full comparison](benchmarking.md#019-candidate) remain historical.
  The tagged matrix and both five-architecture index suites passed; see
  [release evidence](releasing.md#published-stable-release--019).

- Version **0.1.8** (tag `v0.1.8`) optimizes native-width Unicode
  text output after profiling the complete UTF-8 round trip. Its
  [Unicode evidence](benchmarking.md#018-unicode-encoding) records matched
  ASCII/Latin-1/BMP/astral cases, callback/limit checks and memory tradeoffs.
  The [full comparison](benchmarking.md#018-candidate) remains historical.
  The tagged matrix and both five-architecture index suites passed; see
  [release evidence](releasing.md#published-stable-release--018).

- Version **0.1.7** (tag `v0.1.7`) optimizes baseline compact
  rendering with one conservative output proof, initialized byte storage and
  fused ASCII copying. [Baseline encoding evidence](benchmarking.md#017-baseline-encoding)
  separates traversal/rendering and records boundary, callback and limit checks.
  Its [full eight-library suite](benchmarking.md#017-candidate) remains historical.
  The tagged matrix and both five-architecture index suites passed; see
  [release evidence](releasing.md#published-stable-release--017).

- Version **0.1.6** (tag `v0.1.6`) retains a single compact
  traversal through native values and snapshots only pending ancestors before
  callbacks. [Mixed-graph evidence](benchmarking.md#016-mixed-graph-encoding)
  covers early/late UUIDs, wrapper datetimes, fully typed responses and log lines.
  The full [0.1.6 comparison](benchmarking.md#016-candidate) remains historical.
  The tagged matrix and both five-architecture index suites passed; see
  [release evidence](releasing.md#published-stable-release--016).

- Released **0.1.5** (tag `v0.1.5`) optimizes native datetime/date
  formatting, UUID integer export/ASCII output and repeated built-in fixed
  timezone offsets. [Native-type measurements](benchmarking.md#015-native-type-encoding)
  cover CPython 3.15 and the older-runtime export path on CPython 3.12.
  The [0.1.5 full suite](benchmarking.md#015-candidate) remains historical.
  Local verification and maintenance CI check the current README comparison's
  version, measured inputs and table consistency.
  Custom timezone callbacks remain a significant cost. The complete tagged
  matrix and both five-architecture index suites passed; see
  [release evidence](releasing.md#published-stable-release--015).
- Released **0.1.4** (tag `v0.1.4`) removes unused native-option
  traversal overhead and accelerates long ASCII response fields. See
  [response encoding](benchmarking.md#014-response-encoding) for local
  correctness, sanitizer and benchmark evidence, and
  [release evidence](releasing.md#published-stable-release--014) for the complete
  tagged matrix and index installation checks.
- Service benchmarks are synthetic serialization timings, not a rerun of the real
  hs-utils aiohttp workload; see [performance](performance.md#service-response-workloads).
- Default sync decoding borrows unescaped Latin-1 input through parsing and
  conversion; escaped and wider input retain owned native buffers. The
  [large-object experiment](performance.md#large-object-input-copying) records
  measured savings and scope.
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
