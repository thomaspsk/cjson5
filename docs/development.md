# Development baseline and verification plan

This document separates the historical baseline at commit `a593e4a` from current
implementation and the proposed [requirements](../requirements.md).
Findings and M0–M3 work were reviewed on 2026-12-14. M0/M1 sections are
historical milestone records; current asyncio and synchronous status is recorded below.

## Release preparation

The [rollout/runbook](releasing.md) extends the completed implementation plan
with R0–R4 for public PyPI distribution. `pyproject.toml` now owns static metadata
and the unchanged `0.1.0rc1` version; setuptools 77.0.3+ supplies SPDX/license-file
metadata for the existing CC0 dedication and Unicode License v3 notice. No
runtime dependency, public API or native execution policy changes.

User documentation, contribution/security guidance and a changelog accompany
portable-wheel and publishing workflows. The build expects 20 wheels plus one
sdist and records commit/SHA-256 provenance. Publication requires a matching
release tag, a successful non-PR build from main history and verified artifacts;
production also checks that identical files are already on TestPyPI. Index smoke
checks run installed semantics on each architecture. Account/environment setup,
remote wheel validation and actual publication are tracked in the runbook.

Local validation on macOS arm64, CPython 3.12.8 and Apple clang 21.0.0:

- Editable build/import paths point to this checkout's facade and native extension.
  Root discovery passes 85 tests, including nine release-gate tests for complete
  artifacts, metadata/dependencies, unsupported runtimes, build provenance,
  tag/hash mismatches, auditwheel's compatible platform tags and exact TestPyPI
  file/hash comparisons. The revised validator also passes the complete 21-file
  artifact set downloaded from the remote wheel preview.
- Isolated `python -m build` with setuptools 84.2.1 and wheel 0.48.0 produces a
  wheel from the sdist. Archive coverage and `twine check --strict` (Twine 7.0.0)
  pass. Fresh wheel and source installations each pass all 66 semantic tests in
  isolated mode; metadata, typing, licenses and import locations are checked.
- CMake Release builds the independent C++14 core/storage tool; CTest passes
  parser, encoder and storage checks. Native code is unchanged in this work;
  sanitizers remain part of the remote release gates.
- cibuildwheel 4.3.5 selects exactly the intended 20 non-free-threaded builds.
  actionlint 1.7.12, YAML parsing, local Markdown file links and `git diff --check`
  pass. Portable-wheel builds and index publication require remote evidence;
  local runner-specific wheels are not presented as portable release artifacts.

## M4 implementation

The [performance record](performance.md) defines versioned deterministic workloads,
fresh-process timing/RSS reports, cProfile reproduction, phase heartbeat and
cancellation observations, native arena capacity accounting, an initial input
limit profile and workload-specific optimization targets. Raw before/after
observations accompany the record. Numeric snapshotting selects the stricter
integer cap directly instead of allocating/sorting a cap list per value. Project
precedence on ties and dynamic interpreter-limit changes from callbacks remain
covered for values, keys, signs, disabled limits and sync/async encoding.

Linux arm64 on GIL-enabled CPython 3.11–3.14 is a separate CI validation candidate,
using fresh wheel/source installs, semantic/async tests and the independent core.
See the linked PR checks for actual remote results; configuration alone is not
evidence of platform support. No other runtimes, dependencies or public APIs are
added. The performance record contains measured outcomes and validation details.

## M3 implementation

`aloads`, `aload`, `adumps` and `adump` are explicit coroutine functions with the
sync signatures and policies. `_async.py` uses asyncio's shared default executor
only for owned native parsing/rendering. Native jobs in `async.cpp` contain an
atomic stop token, source, arena and output; executor arguments retain the capsule
until completion. Only cancellation may race with another job operation. Every
binding entry catches native exceptions; capsule cleanup detaches the GIL.

Python materialization, object policies, container copying and the shared encoder
snapshot generator yield after 256 work items or 65,536 copied code points.
Strings/keys/source/output cross the binding in chunks; wide containers assemble
incrementally. Numeric/object/default callbacks run in the awaiting task on its
loop thread/context. Native scanners/renderers check cancellation every 65,536
units and 256 nodes/edges, including long comments, strings, identifiers, numeric
lexemes and indentation. Cancellation is re-raised, signals workers and retrieves
their eventual failures. No further hooks/I/O are scheduled once observed.

Async streams require coroutine-function read/write/drain methods, validated
before calling them. Readers enforce size caps before adding another chunk;
writers serialize first, retry short writes in order and await drain after each
accepted write. Methods that complete without suspension still get cooperative
checkpoints. Streams remain open and unflushed; no blocking file adapter is
inferred. Input and output remain fully buffered; callers must not mutate/share
input graphs or streams during a call.

### M3 local validation record

Validated on macOS arm64, CPython 3.12.8, Apple clang 21.0.0, C++14.

- Checkout imports resolve to `src/cjson5/__init__.py` and its `_core` extension.
  Root unittest discovery passes 75 tests, including 12 M3 tests; public stub
  parameters match runtime signatures. Existing sync tests remain passing.
- M3 tests cover deferred coroutine execution; import without a loop/background
  threads; sync/async values, encodings, options, warnings, errors and limits;
  hook order/precedence/thread/context/reentrancy and exception identity;
  async-callback rejection; cancellation during source transfer, native work,
  materialization, snapshots, hooks, reads, writes and drain; surviving-worker
  lifetime/error retrieval; partial-result/reference cleanup; stream protocols,
  sequential short writes/backpressure; concurrent calls and phase heartbeats.
  A separate helper-thread check suppresses Python bytecode thread switching
  during native job parse/render, verifies GIL release and rejects concurrent
  access to the busy job.
- Native CMake/CTest and ASan/UBSan cover parser/renderer recovery and cancellation
  tokens alongside the existing 40,000 parser and 20,000 renderer seeded fuzz
  cases. Binding syntax uses `-Wall -Wextra -Werror`. A separate ASan/UBSan extension
  passes all 65 semantic tests, including actual running-worker cancellation and
  surviving-worker cleanup. LeakSanitizer is disabled for the unsanitized host
  Python; refcount/weakref checks supplement lifetime coverage. This is bounded
  fuzz/sanitizer coverage, not an exhaustive allocation-failure audit. The macOS
  Python launcher consumes DYLD_INSERT_LIBRARIES: re-export it in the parent test
  process before running subprocess import checks. The ordinary import test also
  passes without instrumentation. CI now includes instrumented binding tests.
- Isolated `uv build --offline` produces an sdist and a wheel from that sdist.
  Archive checks include the async facade, native binding and stubs. Fresh wheel
  and source installations each pass all 65 semantic tests in isolated mode,
  importing their own installed extension. Local Markdown links, stub signatures
  and `git diff --check` pass. No packages are published.

### M3 measured limits (ASY-04/06, SAFE-04)

Command: `.venv/bin/python benchmarks/asyncio_phases.py --count 100000 --repeat 3`.
Three fresh processes, no warmup, setuptools `-O3`, same local runtime/compiler as
above. A 1 ms heartbeat runs alongside each separately measured phase; the table
reports median phase duration and the largest observed gap across the three runs.
Inputs are a 100,000-integer array (588,891 source characters), a 100,000-member
object snapshot (1,877,780 output characters), and a 6,400,005-character comment
plus scalar. Phase preparation is excluded from time but included in process peak
RSS. The harness records import paths, runtime/compiler settings and individual
observations as JSON. It uses stdlib resource on macOS/Linux.

| Phase/workload | Median seconds | Largest heartbeat gap (ms) |
| --- | ---: | ---: |
| Source transfer, integer array | 0.00225 | 1.913 |
| Native parse, integer array | 0.01559 | 1.853 |
| Python materialization, integer array | 0.20266 | 2.609 |
| Python snapshot, object | 0.32141 | 12.780 |
| Snapshot transfer, object | 0.23551 | 2.896 |
| Native render, object | 0.02503 | 1.385 |
| End-to-end aloads, integer array | 0.22039 | 2.460 |
| End-to-end adumps, object | 0.61671 | 24.555 |
| Native parse, long comment | 0.00859 | 1.334 |

All phases show heartbeat progress independently. Cancellation during Python
materialization reached the task in 0.031–0.040 ms; snapshot cancellation took
0.078–0.089 ms. Cancellation of a running native comment parse reached the task
in 0.036–0.043 ms and worker completion in 0.422–0.475 ms. Cancellation of
rendering a 6,400,000-character Unicode scalar reached the task in 0.032–0.071 ms
and worker completion in 0.165–0.223 ms. None of these operations had completed
when cancelled. Peak RSS across the whole sequential workload was
295,878,656–297,877,504 bytes; this includes graphs, prepared jobs, arenas and
outputs coexisting and is not per-phase memory or an input amplification bound.

These are machine-specific observations, not ordinary test thresholds or latency
promises. Sorting, hashing, decimal/hex conversion, option validation, mutable
byte snapshots, final string joins, error-coordinate scans, Python/native
allocations/reallocations and cleanup remain indivisible. User hooks may block for
arbitrary time. The larger snapshot/end-to-end gaps include allocation and cleanup
costs; batching cannot bound those costs. Large binary snapshots or single scalar
conversions can produce larger gaps than these workloads. No parallel speedup,
constant-memory streaming or universal cancellation deadline is claimed.

### M3 traceability (QA-01)

| Requirements | Concrete coverage in tests/test_async.py |
| --- | --- |
| ASY-01/02 | coroutines_lazy_validation_and_sync_import |
| ASY-03 | decode_values_errors_limits_and_warning_parity, encoder_parity_and_failures, hooks_context_order_reentrancy_and_identity |
| ASY-04 | concurrent_calls_and_cooperative_phase_progress, native_job_gil_release_and_access_isolation; benchmarks/asyncio_phases.py |
| ASY-05/06 | stream_protocols_short_writes_limits_and_ownership, cancel_reads_writes_drain_and_no_further_io |
| ASY-06/07 | cancel_hooks_and_snapshot_cleanup, cancel_materialization_input_and_native_render, native_worker_survives_cancel_and_discards_failure, partial_hook_result_cleanup_and_private_boundary_checks |
| ASY-08, SAFE-01 | concurrent_calls_and_cooperative_phase_progress, native_job_gil_release_and_access_isolation, partial_hook_result_cleanup_and_private_boundary_checks; instrumented binding |

## M2 implementation

The synchronous release candidate implements `loads`, `load`, `dumps` and `dump`.
Python snapshotting and native rendering use explicit stacks; supported subclasses
use base data semantics. Defaults, numeric/key conversion, sorting, collisions,
cycles, depth, replacement chains and output growth follow [the API](api.md).
Unicode identifier categories are shared with the decoder. Only owned native
rendering releases the GIL; callbacks run on the calling thread with its context.
File APIs request 65,536-unit reads and write at most 65,536 characters per call,
retry short writes, preserve caller ownership and propagate failures.

Setuptools remains authoritative. `0.1.0rc1` metadata sets a Python 3.11 floor,
includes README/project URLs, source/docs/license notices, public stubs and
`py.typed`, with no runtime dependencies. No packages are published. The
[CI workflow](../.github/workflows/ci.yml) builds isolated sdist/wheel artifacts,
runs root discovery and native CMake tests, and installs both artifacts in fresh
environments for each GIL-enabled CPython 3.11–3.14 on Linux/macOS/Windows.
This is the proposed validation matrix, not evidence for other architectures,
free-threaded builds, PyPy or subinterpreters; see the PR's checks for remote results.
The wheel is built from the sdist. CI also runs native ASan/UBSan fuzz checks.
MSVC builds explicitly select UTF-8 source encoding in setuptools and CMake,
including native tests, so Unicode literals do not depend on the ANSI code page.

### M2 local validation record

Validated on macOS arm64, CPython 3.12.8, Apple clang 21.0.0, C++14.

- Editable extension built; imports resolve to this checkout's facade and
  `_core.cpython-312-darwin.so`. Root discovery passes all 63 tests, with no
  expected failures. Public stub parameter names/kinds match runtime signatures.
- Encoder tests exercise 192 formatting combinations, 1,000 finite float round
  trips, 500 generated strict-JSON trees, all supported types/subclasses, nonfinite
  values/keys, key sorting/coercion/collisions, default graphs, cycles/shared
  references, 2,500-level nesting, size/depth/integer limits, callback identity,
  awaitable rejection/cleanup, reentrancy, caller thread/context and concurrency.
  A helper-thread check with bytecode switching suppressed verifies native render
  GIL release. Stream checks include byte-by-byte UTF input, current positions,
  limits before further reads, short/None writes, bad protocols, partial failures,
  open streams, unchanged exception identity and silent calls.
- CMake/CTest passes both independent native targets. Encoder ASan/UBSan passes
  10,000-level nesting, output-cap boundaries, malformed snapshots and 20,000
  seeded Unicode/formatting/failure-recovery cases (seed 20261214). Parser fuzz
  coverage remains 40,000 seeded inputs/mutations. Binding syntax compiles with
  `-Wall -Wextra -Werror`. An instrumented extension passes all 53 semantic tests
  (excluding checkout-location/bootstrap tests). LeakSanitizer is disabled for
  the unsanitized host Python; this is not an allocation-failure audit or sustained
  coverage-guided fuzz campaign.
- Isolated `uv build --offline` produces an sdist and a wheel from that sdist.
  Fresh local installs of each pass all 53 semantic tests in isolated mode.
  Local Markdown links and `git diff --check` pass.
- Reproducible distribution checks are provided by `tools/check_archives.py`,
  `tools/check_installed.py` and `tools/test_distributions.py`. They inspect
  sources, native headers, docs, typing and license notices; verify isolated
  imports/metadata; and run all 53 semantic tests separately for wheel and source
  installations. The bootstrap suite separately checks checkout import paths.

Build artifacts and run fresh-install checks with:

```sh
python -m pip install build
python -m build
python tools/check_archives.py dist
python tools/test_distributions.py dist
```

The source installation uses isolated build dependencies and may access the
package index. Local builds can instead use `uv build --offline --cache-dir
/tmp/cjson5-uv-cache --out-dir /tmp/cjson5-m2-dist` with a populated build cache.
For binding sanitizers, adapt the M1 command below to `/tmp/cjson5-m2-binding-asan`
and copy both `src/cjson5/__init__.py` and `src/cjson5/_encoder.py`; run the
`test_cjson5`, `test_decoder`, `test_encoder` and `test_streams` modules.

### M2 measured limits (SAFE-04)

Command: `.venv/bin/python benchmarks/encoder.py --count 100000 --repeat 3`.
Same local runtime/compiler as above, setuptools `-O3`, no warmup, three fresh
subprocesses per case. Timing includes snapshotting, native copying/rendering
and Python str construction. Peak RSS includes source graph creation and
simultaneous Python snapshot/native arena/output; baseline is after import.

| Workload | Output characters | Median seconds | Peak RSS range (bytes) | Peak growth / output character (bytes) |
| --- | ---: | ---: | ---: | ---: |
| 100,000 decimal integers | 688,890 | 0.1752 | 78,675,968–79,659,008 | 85.5–87.0 |
| 100,000 Unicode strings, default ASCII escaping | 2,600,000 | 0.1023 | 83,230,720–84,525,056 | 24.5–24.9 |
| 100,000 numeric object members | 1,577,780 | 0.2237 | 112,640,000–114,163,712 | 58.9–60.0 |

These are high-water observations, not allocation accounting, speed comparisons
or universal memory bounds. Snapshotting, shallow container copies, numeric
conversion and final str construction remain GIL-held and can be substantial.
`max_size` caps output growth, not snapshot/arena memory or callback allocations.
File calls buffer whole documents. Adjacent high/low surrogate code points become
one astral character when encoded escapes are decoded; isolated surrogates round
trip. Async APIs/responsiveness remain M3; optimization remains M4.

### Implemented M2 traceability (QA-01)

| Requirements | Concrete coverage |
| --- | --- |
| ENC-01–04, ENC-08 | test_encoder: types_defaults_and_base_subclass_semantics, every_format_combination_and_unicode_identifiers, option_validation_before_callbacks, seeded_strict_json_differential |
| ENC-05/06 | test_encoder: keys_sorting_skipping_and_collisions, floats_nonfinite_keys_and_finite_roundtrips |
| ENC-07, SAFE-02/03 | test_encoder: cycles_shared_graphs_and_default_chains, limits_size_growth_and_deep_explicit_stack; native encoder depth/size checks |
| ENC-09, DEC-11, ERR-02 | test_streams: reads_current_position_short_reads_and_encodings, reader_types_options_limits_and_error_identity, writer_short_counts_none_chunks_ownership_and_options, serialization_before_write_failures_partial_writes_and_silence |
| SAFE-01 | test_encoder: callback_exception_identity_awaitables_reentrancy_cleanup, concurrent_calls_callback_thread_and_context, native_boundary_rejects_malformed_snapshots, gil_released_during_native_render; native/binding sanitizer checks |
| SAFE-04 | benchmarks/encoder.py and measured limits above |
| DIST-01–03 | tools/check_archives.py, tools/check_installed.py, tools/test_distributions.py, public stubs/signature checks, CI matrix and native CMake targets |

## M0 implementation

Setuptools is the authoritative extension build, with isolated build dependencies
in pyproject.toml. The extension is now `cjson5._core`, behind the `cjson5` Python
package. The unsafe rewriting prototype was replaced with a bounded,
Python-independent C++14 container parser, a flat node arena and a separate
binding with owned references and C++ exception translation. No main function or
Python headers enter the native core. CMake builds only the core and native tests.

This deliberately small implementation accepts dict/list trees with quoted,
unescaped keys, comments, ASCII JSON5 whitespace, U+FEFF/line separators between
tokens and trailing commas. It preserves decoded Unicode keys (including embedded
NUL and isolated surrogates), insertion order and last-wins duplicates. It checks
EOF and punctuation and uses explicit lengths throughout. Parsing and conversion
currently retain the GIL. The fixed depth limit is 512 containers.

This establishes M0 and the container foundation for M1, not JSON5 conformance.
Scalar values, key escapes, bare identifiers, complete Unicode grammar, binary
input, configurable limits, public errors/warnings and hooks remain M1 work.
`loads` raises NotImplementedError when it reaches recognized but unimplemented
constructs; malformed supported structure raises ValueError, and depth overflow
raises RecursionError. Full error classification and locations are M1 work.
`dumps` now raises NotImplementedError instead of returning placeholder text.
These temporary exceptions are an intentional API transition; the planned
signatures and exception classes remain in [api.md](api.md). No file or async
APIs are advertised as implemented.

Both existing fixture paths now resolve relative to the test file, and the object
fixture expectation matches `{'facePalm': [[], []]}`. Root discovery includes
explicit expected failures for scalar roots, identifier keys, bytes input (M1)
and encoder output (M2). Remove each marker as its feature lands. These four
examples are a visible backlog, not exhaustive coverage of missing features.

## M1 implementation

`loads` implements the JSON5 decoder contract in [api.md](api.md), covering
SYN-01–08, DEC-01–10 and the decoder portions of ERR-01/02 and SAFE-01–04.
The native parser stores every scalar, numeric lexeme, ordered object member and
key position in a flat arena. An explicit stack supports configurable nesting
without native recursion; postorder completion preserves callback order between
siblings. Full syntax is checked before hooks. Python conversion applies exact
numeric tokens, arbitrary-size integer/float policies, duplicate checks and
bottom-up hooks. Isolated escaped surrogates remain code points; adjacent escaped
pairs combine. Raw string line separators warn once with source coordinates.

The facade validates options, snapshots binary inputs, strictly decodes UTF-8/16/32
using BOM/stdlib-json detection, and owns public errors and warning types. The
binding uses per-call references, RAII and an exception-safe GIL guard around
owned native parsing only. Source copying, conversion and callbacks hold the GIL;
this does not establish async responsiveness. Byte size limits are checked before
snapshot allocation; character limits include comments/whitespace. Integer caps
apply before hooks and retain the active interpreter decimal protection.

Three M0 expected failures are removed; only the M2 encoder test remains expected
to fail. `load`, encoding and async APIs remain later milestones. No new runtime
or platform support is claimed.

### Unicode data

Committed [unicode.hpp](../src/native/unicode.hpp) is reproducibly generated with
CPython 3.12 / Unicode 15.0.0 by
[generate_unicode.py](../tools/generate_unicode.py). The source categories are from
[UnicodeData.txt 15.0.0](https://www.unicode.org/Public/15.0.0/ucd/UnicodeData.txt),
as exposed by stdlib `unicodedata`. ES5 letter categories and continuation
categories are used directly, without Python identifier normalization or extra
Other_ID properties. The generator rejects a different Unicode database version.
Generated data attribution is in [UNICODE-LICENSE.txt](UNICODE-LICENSE.txt);
the project's CC0 license is unchanged. No external JSON5 corpus or implementation
code was imported.

### M1 validation record

Validated on macOS arm64, CPython 3.12.8, Apple clang 21.0.0, C++14.

- Editable extension built successfully; imports confirmed the checkout's facade
  and `_core.cpython-312-darwin.so`.
- Root unittest discovery: 47 tests, 46 passing and one expected M2 encoder failure.
  The 24 M1 tests cover accepted/rejected grammar, UTF encodings, exact hook
  arguments, source-order precedence, exception identity, reentrancy, caller
  thread/context, awaitable rejection, warning filters, coordinates and boundary
  limits. They also cover 500 seeded strict-JSON differential documents, 6,000
  random binary/Unicode inputs, reference/weakref cleanup and concurrent calls.
- Isolated `uv build --offline --cache-dir /tmp/cjson5-uv-cache --out-dir
  /tmp/cjson5-m1-dist` produced an sdist and a wheel from that sdist. A fresh
  environment installed the wheel with no dependencies and passed all 24 M1 tests
  in isolated mode. The Unicode notice is included in both artifacts. Local
  Markdown targets, Unicode regeneration and `git diff --check` passed.
- A helper thread progresses during native parsing while the test suppresses
  Python bytecode thread switching, checking actual GIL release.
- CMake/CTest passed with no Python headers in the core. Native ASan/UBSan passed
  accepted/rejected cases, all prefixes of a mixed JSON5 document, 10,000-level
  explicit-stack nesting and 40,000 seeded random/mutation inputs (seed 20261214).
- A separate ASan/UBSan extension build passed all 24 M1 Python tests, including
  callback-failure cleanup. Binding syntax compiled with `-Wall -Wextra -Werror`.
  LeakSanitizer was disabled for the unsanitized host Python; Python refcount and
  weakref checks supplement these bounds/UB checks. This is not an exhaustive
  allocation-failure audit or sustained coverage-guided fuzz campaign.

To reproduce the instrumented binding check, build into a separate directory:

```sh
CFLAGS='-O1 -g -fsanitize=address,undefined -fno-omit-frame-pointer' \
CXXFLAGS='-O1 -g -fsanitize=address,undefined -fno-omit-frame-pointer' \
LDFLAGS='-fsanitize=address,undefined' \
.venv/bin/python setup.py build_ext --force \
  --build-temp /tmp/cjson5-m1-binding-asan/temp \
  --build-lib /tmp/cjson5-m1-binding-asan/lib
cp src/cjson5/__init__.py /tmp/cjson5-m1-binding-asan/lib/cjson5/
```

On macOS preload the compiler's `libclang_rt.asan_osx_dynamic.dylib` with
`DYLD_INSERT_LIBRARIES`; use `ASAN_OPTIONS=detect_leaks=0` and
`UBSAN_OPTIONS=halt_on_error=1:print_stacktrace=1`. Set `PYTHONPATH` to the separate
build lib directory, verify `_core.__file__` there, and run root discovery with
`-p test_decoder.py`. This explicit alternate import is only for the instrumented
build; ordinary verification must import the checkout's extension.

### Measured limits (SAFE-04)

[benchmarks/decoder.py](../benchmarks/decoder.py) measures end-to-end `loads` time
and process peak RSS in fresh subprocesses. Command:
`.venv/bin/python benchmarks/decoder.py --count 100000 --repeat 3`.
The setuptools build used the host's `-O3` default; three fresh-process measured
runs per case, no in-process warmup. This includes input creation in peak RSS,
source/arena coexistence and materialized output. Baseline is measured after
imports and before input creation. It is a high-water measurement, not exact
allocation accounting or a memory budget.

| Workload | Source characters | Median seconds | Peak RSS range (bytes) | Peak growth / source character (bytes) |
| --- | ---: | ---: | ---: | ---: |
| 100,000 decimal integers | 588,891 | 0.0592 | 56,623,104–58,638,336 | 62.5–65.6 |
| 100,000 Unicode strings | 900,001 | 0.0149 | 68,304,896–70,696,960 | 54.0–56.4 |
| 1,000,000-character comment plus scalar | 1,000,005 | 0.00350 | 25,444,352–25,788,416 | 5.85–5.88 |

The arena has substantial per-node overhead. `max_size` limits input units, not
peak memory. These observations support no speed comparison or universal memory
bound; optimization remains M4. Parser scanning is linear apart from bounded
Unicode range searches; hash tables, numeric conversions, hooks and allocations
have their own costs. Input copying, large scalar conversions and object assembly
remain indivisible GIL-held work pending the M3 conversion design.

## Build and verification workflow

From the repository root, with a C++14 compiler and Python development headers:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -e .
.venv/bin/python -c 'import cjson5; from cjson5 import _core; print(cjson5.__file__); print(_core.__file__)'
.venv/bin/python -m unittest discover -s tests -v
cmake -S . -B /tmp/cjson5-native -DCMAKE_BUILD_TYPE=Debug
cmake --build /tmp/cjson5-native
ctest --test-dir /tmp/cjson5-native --output-on-failure
```

The editable import should resolve to `src/cjson5/__init__.py` and the built
`src/cjson5/_core` extension in this checkout. Remove any old top-level cjson5
extension artifacts from earlier builds if they shadow the facade. Do not use
`PYTHONPATH` to mask a failed extension build. No runtime dependencies are added.

Native bounds/lifetime checks, using a compiler with ASan/UBSan support:

```sh
clang++ -std=c++14 -Wall -Wextra -Werror -g -O1 -fsanitize=address,undefined -fno-omit-frame-pointer -Isrc/native src/native/parser.cpp tests/native/test_parser.cpp -o /tmp/cjson5-sanitized
/tmp/cjson5-sanitized
```

The native executable checks syntax failures, every prefix of a mixed JSON5
sample, depth boundaries, embedded NUL and 40,000 random/mutated inputs with seed
20261214.
This bounded smoke fuzz run is not sustained coverage-guided fuzzing or an
allocation-failure audit. Python tests also compare 100 seeded container trees
against stdlib json and exercise repeated error recovery and silent calls.

## M0 validation record

Validated locally on macOS arm64, CPython 3.12.8 and Apple clang 21.0.0.
The local environment used setuptools 84.2.1 and wheel 0.48.0. After fetching
these declared build dependencies, isolated editable installation and
`uv build --offline --cache-dir /tmp/cjson5-uv-cache --out-dir /tmp/cjson5-m0-dist`
both succeeded using the populated cache. The ordinary pip workflow above uses
the same setuptools backend and build requirements.

- Root discovery: 23 tests, comprising 19 passes and four expected failures for
  documented M1/M2 features. Confirmed the checkout's facade and `_core` imports.
- CMake/CTest: native core compiled without Python headers; native checks passed.
- ASan/UBSan: native checks, prefix truncations and 20,000 seeded fuzz cases passed
  without sanitizer diagnostics. Binding syntax also compiled with warnings
  treated as errors.
- Built an sdist and a wheel from that sdist. Installed the wheel without
  dependencies into a fresh environment and verified imports and container
  decoding using Python's isolated mode. This validates only the local runtime;
  the proposed distribution matrix remains M2 work.
- Local Markdown links and `git diff --check` passed. The host Python linker
  emitted duplicate-rpath warnings; builds and wheel smoke checks succeeded.

No performance or complete-conformance claims follow from these checks.

## Historical prototype baseline

| File | Observation |
| --- | --- |
| README.md (original) | Intended efficient C++ JSON5 parsing into Python objects; installation/development text was placeholder content. |
| setup.py | Version 0.1.0, one setuptools extension named cjson5; no isolated build configuration or support matrix. |
| CMakeLists.txt | C++14 executable with RUNNING_MAIN; independent of the setuptools build. |
| Pipfile | Historical Python 3.10.3 pin and setuptools dependency, not an established support policy. |
| src/cjson5.cpp | Partial character state machine; loads returns transformed str and prints it; dumps returns the literal 'potato'. Scalar value conversion is absent. |
| tests/test_cjson5.py | Ten unittest methods; object-return assertions conflict with current code; dumps only prints. Two fixture paths depend on the working directory. |
| tests/data/ | The object fixture contains facePalm: [[], []], but its test expects {}; the array fixture is empty. |
| LICENSE | CC0 1.0 Universal text. Preserve it; review licenses for any imported corpus/code separately. |

Native defects visible during inspection: Python objects are used in the
RUNNING_MAIN path despite Python.h being excluded; a PyObject struct is copied
onto a stack and its owning reference is not released; a state function has a
missing return path; native exceptions are not caught at the binding boundary;
repeated strlen creates avoidable rescanning; end-of-input validity is not
checked. Unicode, escapes, identifiers, scalar roots and primitive values need
substantial implementation. Existing fixtures are not a conformance suite.

## Historical documentation-pass checks

Host interpreter: Python 3.12.8.

```sh
python3 setup.py build_ext --build-temp /tmp/cjson5-requirements-build/temp --build-lib /tmp/cjson5-requirements-build/lib
clang++ -std=c++14 -DRUNNING_MAIN -fsyntax-only src/cjson5.cpp
```

The extension build stopped at ModuleNotFoundError: setuptools. This is an
environment prerequisite failure; it does not prove the extension compiles or
fails compilation. The C++ standalone syntax check failed with unknown PyObject /
PyDict_New and warned about a non-void function missing a return. No native runtime
tests were executed in that pass. The M0 workflow above supersedes these baseline
diagnostic commands.

## Implementation order

1. M0 (implemented): declared isolated build dependencies, local environment,
   separate core/binding/test dependencies, safe binding exception paths, corrected
   fixtures and root test discovery. Failing functional cases remain explicit.
2. M1 (implemented): complete decoder grammar, pinned Unicode category tables,
   scalar arena values, source-order Python conversion, strict binary decoding,
   public diagnostics/limits, hooks and native-only GIL release. The positive and
   negative decoder matrix and native/binding sanitizer checks pass locally.
3. M2 (implemented): serializer/snapshotting, formatting, cycles, synchronous file
   protocols, typing, metadata and isolated wheel/source distribution checks.
   CI exercises the proposed runtime/platform validation matrix.
4. M3 (implemented): resumable conversion/snapshotting, cancellable GIL-free
   workers, async stream protocols and measured phase responsiveness.
5. M4 (implemented profiling/optimization; platform evidence in PR checks):
   reproducible workloads, phase/memory observations, integer snapshot cap
   optimization and Linux arm64 validation coverage; see [performance](performance.md).

Use `python -m unittest discover -s tests -v` from the repository root once the
extension is built and importable. Resolve fixtures relative to `__file__`.
Do not mask a broken native build by importing an unrelated installed cjson5.
Use the current workflow above; the historical commands are baseline evidence.

## Acceptance coverage

Each implemented feature should reference its requirement ID in test names,
comments or a small coverage index. Test semantics and failure behavior rather
than duplicating parser state transitions. The following examples are test vectors,
planned coverage beyond the initial M0 tests.

| Requirements | Representative acceptance cases |
| --- | --- |
| SYN-01/02, DEC-01/02 | Scalar true/null/string/number roots; mixed nested containers; comments before/after root; reject empty, comment-only, `{} []`, mismatched braces, missing commas/colons. |
| SYN-02, DEC-03 | Accept `[1,]`, `{a:1,}`; reject `[,]`, `[1,,]`, `{,}`, `{1:2}`, `undefined`, expressions and function syntax. |
| SYN-03 | Accept `$`, `_`, reserved words, non-ASCII letters, escaped identifiers and valid combining continuations; reject digit starts and escaped invalid start characters. Test ZWNJ/ZWJ positions. |
| SYN-04/08, DEC-09/10 | Both quote types; slash/quote/control escapes; malformed x/u sequences; identity escapes; reject decimal/octal escapes; LF/CR/CRLF/LS/PS continuations; astral surrogate pairs and lone surrogates; warning filters for raw LS/PS. |
| SYN-05, DEC-05/06 | +1, -0xFF, .5, 1., 1.e2, exponents, signed NaN/Infinity, huge ints, overflow/underflow and float -0; reject 01, 0b1, 0o7, 1_000, 1n, 0x and truncated exponents. |
| SYN-06/07 | All line comment endings including EOF, block endings, comment markers inside strings, all whitespace categories, repeated BOM whitespace; reject unterminated blocks and comments splitting tokens. |
| DEC-04/07 | Last-wins order, duplicates after escape decoding, rejection before object hook, ordered pairs hook with duplicates, hook precedence/bottom-up calls, exact numeric tokens, hook exceptions and recursive calls. |
| DEC-08/11 | UTF-8/16/32 with/without BOM, malformed bytes, multibyte chunk boundaries, NUL outside/inside strings, partial reads, reader exceptions and open stream ownership. |
| ENC-01–06/08 | Every type and option combination; finite float round trips; NaN-aware equality; non-string keys/collisions, mixed sort keys, Unicode quoting, default callbacks and unsupported values. Parse every generated output. |
| ENC-07/09 | Direct/indirect cycles including default replacements, repeated shared acyclic children, depth with cycle checking off, silent stdout/stderr, partial writes and writer failures. |
| ERR-01/02 | Precise character positions after multibyte and astral text; CRLF and Unicode line separators; EOF positions; subclass/alias behavior; callback, encoding and I/O exception identity. |
| SAFE-01–03 | Boundary at cap and cap+1 for depth/size/integer digits; hex and custom hooks cannot bypass configured caps; embedded NUL; allocation-failure cleanup, refcounts and sanitizers. |
| ASY-01–08 | Sync/async parity, coroutine behavior, hook thread/context, heartbeat progress, cancellation in every phase, backpressure, no new writes/hooks after cancellation, independent concurrent calls, surviving workers and cleanup. |
| DIST-01–03, QA-01 | Fresh wheel/sdist install/import on each supported runtime/platform; native core builds without Python; no missing sources, stubs or license; root test discovery. |

Round trips use string-keyed, acyclic supported values. Account for tuple->list,
non-string key coercion, custom hooks, nonfinite values and NaN inequality;
`loads(dumps(x)) == x` is not universal.

### Implemented M1 traceability (QA-01)

| Requirements | Concrete coverage in tests/test_decoder.py unless noted |
| --- | --- |
| SYN-01/02, DEC-01/02/03 | mixed_values, reject_extensions_and_incomplete_tokens, strict_json_differential; bootstrap structural failures |
| SYN-03 | identifier_names_and_categories; native Unicode category boundaries |
| SYN-04/08, DEC-09 | string_escapes_and_literal_controls, surrogates_and_no_normalization |
| SYN-05, DEC-05/06 | numbers, numeric_tokens_constants_and_uncoerced_results |
| SYN-06/07 | comments_and_whitespace; native prefix/fuzz/mutation checks |
| DEC-04/07 | duplicate_policy_and_positions, hooks_source_order_precedence_and_reentrancy, callback_exception_identity, callback_awaitables_rejected_and_coroutines_closed |
| DEC-08 | binary_encodings_bom_detection_and_snapshot, seeded_binary_unicode_failure_recovery |
| DEC-10, ERR-01/02 | single_warning_location_filters, error_subclass_alias_and_coordinates, argument_validation, callback_exception_identity |
| SAFE-01 | cleanup_partial_results_and_hook_failures, concurrent_calls_hook_thread_and_context, gil_released_only_during_native_parse; native and binding ASan/UBSan |
| SAFE-02/03 | depth_size_boundaries, integer_caps_before_hooks; native 10,000-level stack check |
| SAFE-04 | benchmarks/decoder.py and measured-limits record above |

## Differential tests, fuzzing and benchmarks

Compare the strict-JSON subset with stdlib json. For JSON5 syntax, consult the
[official JavaScript implementation](https://github.com/json5/json5) and two
independent Python implementations:
[json5](https://github.com/dpranke/pyjson5) and
[pyjson5](https://pyjson5.k6i.de/en/latest/).
They are development references, not runtime dependencies. Their numeric ranges,
duplicate handling, diagnostics and formatting differ; no majority vote overrides
the grammar or this project's explicit policies. The json5 project's duplicate
key option is precedent for allow_duplicate_keys, not a standard requirement.

Pin external test corpus/reference versions and retain license/attribution before
vendoring. Include both accepted and rejected inputs, generated nested values,
random Unicode/byte sequences and truncated tokens. Run native fuzz entry points
under AddressSanitizer/UndefinedBehaviorSanitizer where supported, including error
paths and cancellation lifetimes. Use debug CPython/refcount checks when useful.
No crash, memory corruption, native UB or persistent leak is acceptable.

Record interpreter/compiler/OS/architecture, optimization flags, corpus sizes,
warmup and repeated timings. Separate tiny config latency, large arrays/objects,
numeric-heavy, string/Unicode-heavy, comment-heavy and adversarial/deep inputs.
Measure loads/dumps throughput, peak RSS, and async heartbeat gaps/cancellation
latency, including source conversion and Python materialization. Never turn
machine-specific timing thresholds into ordinary unit-test requirements.

For the initial async performance gate, demonstrate heartbeat progress through
large input parsing, output rendering and Python graph conversion independently,
then report maximum gaps rather than asserting a universal millisecond promise.
Callbacks that intentionally block must be identified separately. If a long
GIL-held phase starves the heartbeat, resolve or document that limitation before
advertising the async API; do not label offloading alone sufficient.
