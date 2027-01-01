# Comparing library performance over time

For a quick comparison, see [speed and memory](../README.md#speed-and-memory).
Released **0.1.13** (tag `v0.1.13`) has
[fused-encoder A/B measurements and the current full comparison](#0113-candidate).
[Publication evidence](releasing.md#published-stable-release--0113) records the
completed gates.
Released **0.1.12** (tag `v0.1.12`) has
[error-path measurements and the current full comparison](#0112-candidate).
[Publication evidence](releasing.md#published-stable-release--0112) records the
completed gates.
Released **0.1.11** (tag `v0.1.11`) has
[string-decoding measurements](#0111-decoding-strings) and the
[current full comparison](#0111-candidate).
[Publication evidence](releasing.md#published-stable-release--0111) records the
completed gates.
Released **0.1.10** (tag `v0.1.10`) has
[local correctness and comparison evidence](#0110-candidate).
Released **0.1.9** (tag `v0.1.9`) has
[decoder measurements](#019-decoding) and a
[historical full comparison](#019-candidate).
Released **0.1.8** (tag `v0.1.8`) has
[Unicode encoder evidence](#018-unicode-encoding) and a
[historical full comparison](#018-candidate).
Released **0.1.7** retains its historical
[baseline encoder evidence](#017-baseline-encoding) and [full comparison](#017-candidate).
Released **0.1.6** retains its historical
[mixed-graph encoding evidence](#016-mixed-graph-encoding) and
[full comparison](#016-candidate).
Released [0.1.5 native-type measurements](#015-native-type-encoding)
profile datetime/date/UUID encoding and compare the same frozen harness on
CPython 3.15 and the CPython 3.12 integer-export fallback.
The [0.1.5 candidate comparison](#015-candidate) records the fresh full benchmark
suite against seven references and remains historical.
The [0.1.4 response comparison](#014-response-encoding) and
[full suite](#014-candidate) remain historical, as does [0.1.3](#013-candidate). The
[0.1.2 preparation measurements](#stable-012-development-build)
retain the preceding full-suite results. Historical [stable 0.1.1](#stable-011-development-build),
[published rc3/rc4](#published-rc3-versus-rc4) and earlier measurements remain
separately labelled.

You can [run the benchmarks yourself](#run-and-retain-a-baseline) with
[libraries.py](../benchmarks/libraries.py). The [performance guide](performance.md)
also covers async calls and how to choose limits for your own data.

## 0.1.13 candidate

The candidate fuses the default encoding path behind a size gate. The 0.1.12
build encoded default `dumps` in two stages — a Python-level builtin copy
feeding a UTF-8 render pass — and the candidate renders builtin-shaped
documents up to 64 nodes and 4,096 text characters in a single native pass.
Larger documents and walker rejections (cycles, depth past 512, non-builtin
containers, non-string keys, overflowing ints, non-finite floats, unpaired
surrogates) keep the unchanged two-stage path, so large default encodes retain
GIL release; accept/reject behavior mirrors the two-stage path, so output stays
byte-identical (42/42 differential probe).

Protocol: macOS arm64 (Apple M1 Max, 64 GiB), CPython 3.15.3, source checkout
at commit `c32700d` (branch `perf/encoder-fusion`, working tree carrying the
review fixes) with `project.version` set to 0.1.13 before the forced native
rebuild; 100,000-record workloads, five timing rounds and three memory probes
per row, with timing iterations calibrated independently per row against the
50 ms target. The complete eight-library comparison is the
[retained report](../benchmarks/results/v0.1.13-2026-12-31.json), rendered
into the [README comparison](../README.md).

Focused interleaved A/B (five rounds, alternating builds per round) against the
0.1.12 `main` build: the gated default path tracks the untouched configured
path within ±1 percentage point at both 1,000- and 10,000-record batches
(min ratios 1.042–1.047× vs 1.043–1.051×) — parity within run-to-run variance,
because large default batches take the unchanged two-stage route by design.
The retained A/B rounds live in
[encoding-fused-ab-0.1.13.json](../benchmarks/results/encoding-fused-ab-0.1.13.json).

## 0.1.12 candidate

The candidate replaces the pure-Python `_coordinates` error scan in
`src/cjson5/__init__.py` with C-level counting and searches (`str.count`,
`str.rfind`). Malformed documents raise the same errors at the same
coordinates; only the error path's implementation changes.

Protocol: macOS arm64 (Apple M1 Max, 64 GiB), CPython 3.15.3, source checkout
at commit `d4b0b67` with `project.version` set to 0.1.12 before the forced
native rebuild; 100,000-record workloads, five timing rounds and three memory
probes per row, with timing iterations calibrated independently per row
against the 50 ms target. The complete eight-library comparison is the
[retained report](../benchmarks/results/v0.1.12-2026-12-30.json), rendered
into the [README comparison](../README.md).

Focused before/after (`benchmarks/suite.py`, same machine, `invalid` case at
count 100,000, five rounds) is retained in the
[before](../benchmarks/results/coordinates-0.1.12-before.json),
[after](../benchmarks/results/coordinates-0.1.12-after.json) and
[independent repeat](../benchmarks/results/coordinates-0.1.12-after-repeat.json)
reports: the malformed-body (`invalid`) decode median falls from 205.43 ms to
6.55/6.65 ms (−96.8%, about 31×), reproduced across independent runs.
Valid-input rows are unchanged within run-to-run variance (±7% between
repeated runs of the same build). Error values, coordinates and messages are
unchanged: 157,336 exhaustive and randomized old/new comparisons produced
zero mismatches, and [tests/test_coordinates.py](../tests/test_coordinates.py)
now pins the rewrite against the historical coordinate scan on a deterministic
grid of mixed line breaks (repeated CRs, positions between CR and LF,
U+2028/U+2029) and exercises the error, limit and warning surfaces.

## 0.1.11 decoding strings

**Released as tag `v0.1.11`.** See the
[scope and acceptance plan](decoder-0.1.11-plan.md). The baseline is a fresh local
rebuild of published 0.1.10 source at `fe14d4c`; the candidate is the working diff
on that commit, with `project.version` set before building. Neither build is a
downloaded wheel. Compiler commands, source/extension identities and fixture
digests are retained in the [before](../benchmarks/results/decoding-strings-0.1.11-before.json)
and [after](../benchmarks/results/decoding-strings-0.1.11-after.json) reports and
redacted [baseline](../benchmarks/results/decoding-strings-0.1.11-before-build.txt)
and [candidate](../benchmarks/results/decoding-strings-0.1.11-after-build.txt) build logs.

The [frozen harness](../benchmarks/decoding_strings.py) has 14 fixtures and 126
timed variants: text/bytes, JSON5/strict JSON, MeteorJSON/stdlib controls and a
direct native entry. All results are checked outside timing. Seven alternating
calibrated 50 ms rounds run separately from builds, profiles, tests and memory
probes. The same harness, inputs and reference versions are used before/after.

### Matched strict UTF-8 byte decoding

| Workload | 0.1.10 | 0.1.11 candidate | Change in time |
| --- | ---: | ---: | ---: |
| ASCII body | 181.23 µs | 180.28 µs | −0.5% |
| Short quote/backslash/newline escapes | 194.82 µs | 181.33 µs | −6.9% |
| Raw Unicode, no escapes | 317.23 µs | 318.51 µs | +0.4% |
| Unicode plus newline escapes | 418.07 µs | 274.45 µs | −34.4% |
| BMP body with one late escape | 414.02 µs | 278.81 µs | −32.7% |
| Long ASCII fields with trailing escapes | 358.29 µs | 209.33 µs | −41.6% |
| Short-string array | 130.68 µs | 132.04 µs | +1.0% |
| Dense escapes | 139.43 µs | 143.21 µs | +2.7% |
| Tiny body | 0.703 µs | 0.690 µs | −1.8% |

The largest gains apply to long escaped fields and escaped wide documents.
Unescaped Latin-1/BMP/astral, plain ASCII and tiny calls are effectively unchanged
(about ±2% here). This is not a blanket Unicode speedup. The established wide
unescaped path is retained. Native UTF-8 normalization, wide Python-string
construction and per-call overhead remain; no encoder or `dumps_bytes` change
is included. These synthetic serialization results do not measure hs-utils HTTP
throughput and do not establish speed on other machines or runtimes.
Short-string controls stay within 1–3% across text/bytes and JSON5/strict modes;
dense escaping costs about 3–7% more (the largest increase is JSON5 text input).
Scalar-first admission limits extra lookahead on short strings; the remaining
dense-escape cost is a measured tradeoff, not a claimed win.

### Parsing, construction and call overhead

The [phase/profile record](../benchmarks/results/decoding-strings-0.1.11-profile.json)
embeds seven raw calibrated samples per phase and two separate four-second
macOS sampling profiles. The
[standalone diagnostic](../benchmarks/decoder_string_phases.cpp) embeds the actual
parser and converter, built by [this helper](../benchmarks/build_decoder_phases.py).
Redacted [before](../benchmarks/results/decoding-strings-0.1.11-phases-before-build.txt)
and [after](../benchmarks/results/decoding-strings-0.1.11-phases-after-build.txt)
commands retain the original raw-log digests. Self-sample proportions diagnose
work; they are not elapsed speed ratios.

| Phase, µs | Short escapes, before → after | Unicode + escapes | Long escaped fields |
| --- | ---: | ---: | ---: |
| Owned parsing and cleanup | 88.76 → 88.03 | 267.32 → 125.21 | 244.29 → 109.63 |
| Python construction and cleanup | 102.70 → 90.13 | 109.69 → 110.90 | 106.00 → 94.06 |
| Binary normalization and cleanup | 6.63 → 6.68 | 34.51 → 34.68 | 6.65 → 6.68 |

Before optimization, parsing dominates escaped wide/long bodies. The change
validates plain 32-unit runs in vectorizable blocks and keeps the existing
scalar scanner for flagged blocks/tails. Lookahead begins only after a scalar
pass leaves the read/write gap unchanged, avoiding extra scans of short strings
and dense escapes. Quotes, backslashes, controls, strict
surrogates and JSON5 separators cannot be skipped. A flagged block is consumed
before another lookahead; dense escapes stay linear. In-place copies use memmove
for overlap, retain checked lengths and keep cancellation polling between blocks.

For ASCII input, the parser also proves whether every decoded string/key escape
remains ASCII. Only both proofs enable direct Python ASCII allocation/copy;
non-ASCII escapes in values, quoted keys or bare keys disable it. This removes
the width rescan on common newline/quote escapes without weakening validation.
The general checked Unicode constructors, GIL boundaries, owned source lifetime,
RAII cleanup, initialized list slots and syntax-before-hooks behavior remain.

Tiny native decoding is about 0.42 µs, versus 0.69 µs through the public API;
construction and owned parsing separately take about 0.18 and 0.21 µs. This
isolates the call/control cost but does not optimize it. Phase medians include
cleanup and need not add exactly; owned-parse diagnostics include a source copy,
whereas the unescaped one-byte API path borrows immutable input.

Reproduce the focused comparison with separately built source roots:

```sh
.venv/bin/python benchmarks/decoding_strings.py --source-root BASELINE --source-commit BASELINE_COMMIT --publication published --build-log /tmp/before-build.txt --output /tmp/before.json
.venv/bin/python benchmarks/decoding_strings.py --source-root . --source-commit BASE_COMMIT --working-diff --build-log /tmp/after-build.txt --output /tmp/after.json
.venv/bin/python benchmarks/build_decoder_phases.py --repo . --strings --output /tmp/string-phases
/tmp/string-phases "$PWD" "$PWD/benchmarks" unicode_escaped
```

Each root needs its own importable extension and matching distribution metadata.
The diagnostic requires a Unix-style C++14 compiler and this Python's embedding
library; it is not part of the package build. Use identical interpreter/compiler
flags for baseline/candidate and retain complete fixture/sample identities.

The hs-utils 0.1.10 review confirms malformed bodies now return 400 and all 24
decode-parity cases match, aside from intentionally exact large integers. It
reports unchanged endpoint throughput from 0.1.9, an escaped-body cost of 485 µs
versus 425 µs without escapes, and about a 42% saturated POST /bulk throughput
gap versus MeteorJSON. These are caller-supplied service measurements, not local
0.1.11 results. UTF-8/16/32 autodetection is intentionally preserved; choosing a
UTF-8-only transport policy would be a separate compatibility decision.

### Correctness and local verification

The [verification record](../benchmarks/results/decoding-strings-0.1.11-verification.json)
records all 246 tests passing on CPython 3.15.3 and 3.11.5, plus all 246 under
ASan/UBSan in the instrumented 3.15 binding build. The shared 3.15 verifier also
passed native/CMake checks, archive validation, strict package metadata checks
and fresh wheel/source semantic installs. The older runtime uses the pinned
build tools and root discovery, rather than the full release-tool environment.
Native sanitizers passed 80,000 seeded parser cases, 560 added boundary cases
and 20,000 randomized encoder cases. Bounded checks do not prove exhaustive
memory safety or allocation-failure behavior; LeakSanitizer is disabled for the
unsanitized host Python.

All 36,176 differential observations on 2,261 seeded inputs are unchanged from
0.1.10: values, errors/positions, warnings and hook events. New regressions cover
32-unit edges, dense escaping, overlapping compaction, width changes, strict
surrogates/controls before hooks, JSON5 separators/continuations and callback
GC/reentry, mutable snapshots and exception identity. Wheel/sdist README and
metadata matched the README used for that decoder experiment; their runtime
sources match the decoder implementation. Release preparation below checks the
updated install instructions and dependency pins again.
Local artifacts precede evidence-document finalization and are not tagged
release artifacts. PR CI, the tagged 25-wheel/sdist build and both five-architecture
index suites subsequently passed; see
[release evidence](releasing.md#published-stable-release--0111).

The initial baseline phase batch was discarded because its tiny diagnostic
overlapped a differential check. The complete baseline phase batch was repeated
in isolation; the profile record retains the discard reason and original data
identity. Only isolated runs supply the phase table above.

## 0.1.11 candidate

**Released as tag `v0.1.11`.** The current eight-library comparison
uses a [fresh full default report](../benchmarks/results/v0.1.11-2026-12-29.json):
count 100,000, five timing rounds, 50 ms target,
three independent memory probes and all 368 rows. The report measures the
working diff based on `fe14d4c` on macOS arm64/M1 Max, GIL-enabled CPython 3.15.3.
The focused experiment above separates strict JSON from default JSON5; the full
comparison uses default JSON5. The tagged build and both index installation
suites subsequently passed; the reports retain their pre-publication identities.

Every source/output fingerprint across all 368 rows matches the historical
0.1.10 report. The nested-record byte decode median is 9.18 ms versus MeteorJSON
6.42 ms and stdlib JSON 12.05 ms. cjson5's whole-process peak is 51.05 MiB and
retained result size 7.03 MiB; encode-to-UTF-8 takes 5.00 ms with a 48.78 MiB
process peak. This mostly unescaped record workload is effectively unchanged;
the focused escaped cases above show where the optimization applies. The full
comparison is a fresh current snapshot, not evidence of a universal speedup.
Process peaks include imports, inputs and intermediates and are not allocation
budgets. Retained sizes count shared strings once. Encoder measurements still
use the harness's text-to-UTF-8 adapter, separately from direct `dumps_bytes`.

This 2026-12-29 refresh uses pyjson5 2.1.0 after the
[dependency audit](dependency-audit-0.1.11.md). The original
[2026-12-24 comparison](../benchmarks/results/v0.1.11-2026-12-24.json) remains
historical with its actual pyjson5 2.0.1 version and measured source identity.
All 368 input/output fingerprints match that earlier report, including the
updated reference. Cross-date timing differences include host/run variation;
the matched decoder experiment above establishes the optimization's gains.
The [final release preflight](../benchmarks/results/release-preflight-0.1.11-2026-12-29.json)
passed all 246 tests, updated-tool checks and fresh wheel/source installs; its
artifact README/metadata match the version-pinned release instructions.

## 0.1.10 candidate

**Released as tag `v0.1.10`.**
[Publication evidence](releasing.md#published-stable-release--0110) records
completed release gates. This patch fixes decode correctness:
malformed binary input now raises JSON5DecodeError with the original codec error
as cause, and strict mode validates input string/key scalars before hooks.
Default JSON5 surrogate behavior and callback/I/O exception identity are retained.
The [API contract](api.md#strict-json-decoding) describes the compatibility change.

The [fresh full report](../benchmarks/results/v0.1.10-2026-12-23.json) measures
the 0.1.10 working diff based on `4fc2e70`, built before timing with the candidate
version already set. All eight pinned libraries, 368 rows, 100,000-value fixtures,
five timing rounds, 50 ms targets and three independent memory probes are included.
All input/output fingerprints match the retained 0.1.9 report across all five samples.
The source/build/harness snapshot remained unchanged. Encoder code/policy is unchanged.

For nested records as UTF-8 bytes, cjson5 takes
9.47 ms, versus MeteorJSON's
6.49 ms and stdlib json's 12.16 ms.
The full suite uses default JSON5 decoding; strict validation is measured separately below.
Peak RSS is a whole-process observation, not a matched memory delta or a uniform limit.

### Valid-input cost of the correctness policies

Matched local source builds of 0.1.9 and the 0.1.10 candidate use the
[same reproducible harness](../benchmarks/decode_validation.py) and frozen 0.1.9
workloads. Each version has seven calibrated rounds, 50 ms targets and alternating
fixture order; input construction and oracle validation are outside timing.
These are valid inputs, measured on CPython 3.15.3 / macOS arm64 / M1 Max 64 GiB.

| Strict JSON byte input | Rebuilt 0.1.9 | 0.1.10 candidate | Time change |
| --- | ---: | ---: | ---: |
| Tiny response | 0.682 µs | 0.687 µs | +0.8% |
| 200-entity ASCII body | 179.076 µs | 182.931 µs | +2.2% |
| Body with escapes | 193.330 µs | 195.387 µs | +1.1% |
| Body with Unicode | 304.377 µs | 315.524 µs | +3.7% |

The new strict scalar checks cost about 4% on this Unicode workload; tiny, ASCII
and escaped-body medians change about 1–2%. These sequential version runs on one
host do not establish an HTTP throughput change or a cross-platform guarantee.
[Before](../benchmarks/results/decode-validation-0.1.10-before.json) and
[after](../benchmarks/results/decode-validation-0.1.10-after.json) reports retain all
16 variants, samples, source/build/harness hashes and input identities. Redacted
[baseline](../benchmarks/results/decode-validation-0.1.10-before-build.txt) and
[candidate](../benchmarks/results/decode-validation-0.1.10-after-build.txt) build
logs are retained; reports keep the original raw-log digest. The baseline is a
fresh local rebuild of published 0.1.9 source, not a reused published wheel.

The [local verification record](../benchmarks/results/decoding-correctness-0.1.10-verification.json)
retains evidence for all 241 tests on CPython 3.15.3 and 3.11.5, the 241-test
instrumented binding suite, fresh wheel/source installs, 80,000 seeded native
parser cases and 20,000 randomized encoder cases under ASan/UBSan. Across
36,176 differential observations, 35,648 are unchanged, 464 now reject strict
surrogates and 64 now wrap malformed binary input; there are no unexpected
differences. Distribution README/metadata match the approved README. Tagged CI,
portable wheels and both index installation suites passed; see
[release evidence](releasing.md#published-stable-release--0110). No new throughput improvement
is claimed.

The external hs-utils 0.1.9 review reported no end-to-end change from 0.1.8:
saturated throughput gaps versus MeteorJSON were 10% on POST /small, 21% on
PUT /entity, 41% on GET /page, 44% on GET /large and 42% on POST /bulk.
Its 200-entity body measurements were 429 µs for ASCII, 487 µs with escapes
and 447 µs with non-ASCII, versus MeteorJSON's 221, 217 and 236 µs.
Those are caller-supplied measurements of a separate service workload, not
local candidate measurements or a rerun. They reinforce that the ASCII-only
0.1.9 improvements do not establish realistic request-body throughput gains.

## 0.1.9 decoding

**Released as tag `v0.1.9`.** Publication and tagged verification are recorded in
[release evidence](releasing.md#published-stable-release--019). See the
[scope and acceptance plan](decoder-0.1.9-plan.md).

The [frozen API harness](../benchmarks/decoding.py) covers ten fixtures and
90 timed variants per build: text/bytes, JSON5/strict JSON, MeteorJSON/stdlib
references and a direct native-entry control. It validates every result against
stdlib JSON outside timing, with identical source fingerprints and harness hashes
before/after. Source, extension, raw build-log and fixture identities are retained
in the [before](../benchmarks/results/decoding-0.1.9-before.json) and
[after](../benchmarks/results/decoding-0.1.9-after.json) reports. The
[redacted before](../benchmarks/results/decoding-0.1.9-before-build.txt) and
[after](../benchmarks/results/decoding-0.1.9-after-build.txt) logs retain actual
compiler commands. All measurements use CPython 3.15.3 / macOS arm64 / M1 Max
64 GB, without overlapping builds, tests, profiles or memory/timing runs.

Strict-JSON byte decoding, microseconds; CPython 3.15.3 / macOS arm64:

| Payload | 0.1.8 code baseline | 0.1.9 candidate |
| --- | ---: | ---: |
| Tiny response | 0.690 | 0.683 |
| 200-entity bulk body | 199.124 | 182.976 |
| Bulk body, distinct descriptions | 210.727 | 188.435 |
| 2,000-entity body | 2227.261 | 1961.758 |
| 2,000 unique-field objects | 347.592 | 302.584 |
| 20,000 integers | 770.431 | 733.738 |
| 20,000 floats | 922.292 | 910.903 |
| Bulk with Latin-1/CJK/emoji | 309.795 | 307.899 |
| Bulk with escaped fields | 202.364 | 194.377 |

Five calibrated rounds per build, alternating fixture order. Bulk byte decoding
takes 8–11% less time, the larger body 12% less, and unique-field objects 13%
less. Tiny calls, floats and Unicode-heavy bodies have little measurable gain.
The baseline is frozen 0.1.8 code with metadata advanced to 0.1.9 before building;
the candidate is the working diff on `5bd6a20`, identified by retained hashes.

The [phase driver](../benchmarks/decoder_phases.cpp) embeds CPython and calls the
actual parser and binding converter on six ASCII/unescaped fixtures, with five
alternating calibrated samples per phase. Parsing includes arena destruction;
construction reuses a parsed arena and includes result destruction. Native decode
includes normalization and cleanup but excludes the Python facade/extension-call
dispatch. Phase sums are diagnostic, not an exact decomposition of API time.
The candidate conversion diagnostic receives the same proven-ASCII hint as the
production path; baseline builds omit that flag. The
[phase report](../benchmarks/results/decoding-0.1.9-phases.json) retains samples,
source/driver/binary/build identities, and the actual build-time flag. Redacted
[before](../benchmarks/results/decoding-0.1.9-phases-before-build.txt) and
[after](../benchmarks/results/decoding-0.1.9-phases-after-build.txt) logs are retained.

| Bulk phase | Before (µs) | After (µs) |
| --- | ---: | ---: |
| Parsing and arena cleanup | 83.436 | 75.306 |
| Object construction and cleanup | 105.161 | 91.859 |
| Native decoding and result cleanup | 200.330 | 177.907 |

Object construction was the largest measured phase. The candidate avoids a
redundant Unicode-width scan by directly allocating/copying spans only when the
complete unescaped input is proven ASCII. Empty/single-character reuse remains.
Escaped and Latin-1/BMP/astral input retain checked constructors; no per-string
assumption is inferred from an ASCII prefix. The parser also consumes each object
key, trivia, colon and value as one production, preserving EOF/error positions,
depth/child counts and native cancellation checks. No Python callback runs during
parsing; list placeholders, owned references and lazy policy handling remain.
The final candidate uses public CPython construction APIs.

Separate four-second, one-millisecond native profiles identify repeated string
construction, dict growth and scanner/dispatch work. The ASCII candidate removes
`PyUnicode_FromKindAndData` from the bulk string-building hot path. The
[profile summaries](../benchmarks/results/decoding-0.1.9-profile.json) retain
symbols, counts, raw-log digests and measured extension identity. Self samples
are not elapsed-time ratios.

The tiny-byte native-entry control is 0.495 → 0.484 µs;
the public API is 0.690 → 0.683 µs.
Their difference is roughly 0.2 µs in this harness; call shape and attribute lookup
also contribute, so this is not a pure wrapper benchmark. Per-call overhead
remains. Unicode normalization/construction, escaped inputs and float conversion
remain important gaps; this patch does not accelerate every decoding workload.
No HTTP throughput or all-platform speed claim follows from local timings.

All **234 root tests** passed on CPython 3.15.3, a separate CPython 3.12.8
installation and an instrumented binding build. Five new semantic regressions
cover ASCII span/key/cache boundaries, escaped/Latin-1/wider fallbacks, object
member trivia/EOF errors, GC/reentry/exception identity and mutable-input snapshots,
limits, hooks and async parity. The Unicode single-character/empty-string behavior
and existing list initialization/ownership are retained.

The [frozen differential driver](../benchmarks/decoding_differential.py) ran the
old and new decoders, producing identical values, errors/coordinates,
hook events and warnings across **36,176 observations** on **2,261** seeded
valid/invalid/truncated/mutated inputs, including text/bytes, strict/JSON5, hooks,
duplicates and limits. The shared verifier passed native checks, archive/strict
metadata validation and fresh wheel/source semantic installs. Native Clang
ASan/UBSan passed **80,000** seeded parser fuzz/mutation cases and **20,000**
randomized encoder cases plus boundaries. No sanitizer diagnostics occurred.
LeakSanitizer was disabled for the unsanitized host Python; an external helper
propagates the runtime to subprocess tests. Bounded checks do not exhaustively
test allocation failure or establish other-platform support.

The [verification record](../benchmarks/results/decoding-0.1.9-verification.json)
retains tested identities, log digests and local artifact hashes, including final
README metadata validation. The tagged portable-wheel/runtime matrix and both
five-architecture index suites passed; see [release evidence](releasing.md#published-stable-release--019).
Source/benchmark code did not change after timing.

Reproduce after setting project.version and forcing a build:

```sh
.venv/bin/python setup.py build_ext --inplace --force > /tmp/decoder-build.txt 2>&1
.venv/bin/python benchmarks/decoding.py --label v0.1.9-after --build-log /tmp/decoder-build.txt --output /tmp/decoder-after.json
.venv/bin/python benchmarks/build_decoder_phases.py --ascii-construction --output /tmp/decoder-phases
/tmp/decoder-phases "$PWD" bulk
```

Use the same harness on the frozen baseline, with its metadata advanced before
building and without `--ascii-construction`. The embedding diagnostic requires
Unix-like compiler/Python embedding-library support; only this host was measured.
For native profiling run `benchmarks/decoding.py --label v0.1.9-profile --profile bulk`
and sample its printed PID separately from timings. hs-utils should rerun bulk
body decoding, tiny inputs, distinct-field bodies, escaped/Unicode controls,
strict rejection checks and its saturated/single-client endpoints. This repository
has not rerun that HTTP workload.


## 0.1.9 candidate

**Released as tag `v0.1.9`.** The pre-publication full default suite uses eight
pinned libraries, 100,000-value fixtures, five timing rounds (50 ms batches) and
three isolated memory probes per row. All 368 rows supply the
[historical 0.1.9 README](https://github.com/thomaspsk/cjson5/blob/v0.1.9/README.md#019-comparison).
The [reviewed report](../benchmarks/results/v0.1.9-2026-12-22.json) records 2026-12-22T22:39:38.847579+00:00 through
2026-12-22T22:46:42.348999+00:00, CPython 3.15.3 / macOS arm64, working diff on `5bd6a20`.
Source/build/reference/harness hashes were captured before timing and checked
unchanged afterward; the extension matches the focused after report. All source
and output fingerprints match the historical 0.1.8 report across all five samples
of all 368 rows; this identity check is separate from cross-run speed claims.

For 10,000 ordinary nested records decoded from bytes, cjson5 takes
9.38 ms, against MeteorJSON's
6.51 ms and stdlib's
12.03 ms. Current cjson5 peak RSS is
51.05 MiB and retained decoded size
7.03 MiB. Memory probes include
interpreter/input/allocator variation; they are not matched memory deltas or
uniform bounds. Encoder code and output policies are unchanged. The full suite's
JSON5/Unicode/escaped/numeric rows and raw memory samples remain in the report.

References are stdlib json 3.15.3, MeteorJSON/orjson 3.13.0, ujson 6.1.0,
python-rapidjson 1.26, msgspec 0.23.0 and pyjson5 2.0.1. Publication, portable-wheel
and tagged runtime verification passed; see
[release evidence](releasing.md#published-stable-release--019).


## 0.1.8 Unicode encoding

**Released as tag `v0.1.8`.** Publication and tagged verification are recorded in
[release evidence](releasing.md#published-stable-release--018).

The [frozen harness](../benchmarks/unicode_encoding.py) measures matched ASCII,
Latin-1 accents, CJK/BMP, astral emoji, escaped strings, native values and one
Unicode field first/last. Dense and 100,000-character fields cover the existing
large-Unicode path. There are 28 fixtures and 137 timed variants: native/plain
configuration for `dumps` and `dumps_bytes`, plus 25 compatible MeteorJSON byte
references. ASCII-escaped output and required Unicode-separator spelling differ
from MeteorJSON on three fixtures, which are checked against the Python oracle
and omitted from reference timing. The oracle includes cjson5's documented
escaping of surrogates and U+2028/U+2029. Payload creation/validation occurs outside
timing. Five calibrated 50 ms samples alternate case order.

The immutable baseline uses the 0.1.7 implementation at `470e8d0`, with
`project.version` advanced to 0.1.8 before building. The final candidate measures
the working diff on `8a437a0`, including the MSVC bit-field portability fix; no
rendering policy changed for that fix. Both use CPython 3.15.3 on macOS arm64 /
M1 Max 64 GB, without overlapping builds, tests, timing or profiling. Source,
extension, fixture, harness/dependency and build-log hashes identify both variants;
no historical measurement has been relabelled.

The initial phase experiment attributed most of the sparse Unicode penalty to
constructing the returned Python string. Final matched diagnostics for the
1,000-entity accented page show traversal 344.06 → 360.81 µs,
rendering 390.22 → 357.19 µs, and Python result construction
**144.93 → 15.08 µs**. The CJK result-construction phase is
**229.44 → 35.49 µs**; the astral phase is
244.18 → 72.43 µs. The ASCII result phase is
50.32 → 50.06 µs. Traversal is not the optimized phase.

The standalone [phase driver](../benchmarks/unicode_phases.cpp) embeds CPython and
calls the actual binding copier and renderer. Baseline builds use UTF-8 transport;
`--native-text` builds select the candidate's native-width text pipeline. All
selected baseline cases use UTF-8 text output in 0.1.7, including dense Latin-1
fields shorter than the old large-field threshold. Rendering reuses an owned
snapshot; result construction reuses one prebuilt output; combined timing copies
and renders a fresh snapshot without Python result transport. Facade/argument
parsing is excluded. Phase sums are diagnostic; API timing below establishes the
observable gain. Byte-result construction uses the same canonical UTF-8 bytes
in both diagnostics and does not measure the entire byte-encoding pipeline.
The [phase report](../benchmarks/results/unicode-encoding-0.1.8-phases.json) retains
all samples, unit widths, output hashes and source/driver/binary/build identity.

Separate four-second native API profiles at one millisecond intervals contain
`unicode_decode_utf8` and `unicode_decode_utf8_impl` among the leading baseline
Latin-1 self samples. The candidate Latin-1 profile removes that decoding work;
rendering, copies and traversal remain. The ASCII control retains its UTF-8 path.
[Redacted profile summaries](../benchmarks/results/unicode-encoding-0.1.8-profile.json)
retain raw digests and measured extension identity for both cases/variants.
Self-sample distributions diagnose work; they are not elapsed speedup ratios.

The compact traversal now tracks a source-width hint as strings are copied,
without additional callbacks or a second graph walk. Eligible non-ASCII
`ensure_ascii=False` text results render into owned one-, two- or four-byte units.
After native rendering returns and the GIL is restored, existing width-specific
Python conversion helpers construct the string. No Python object buffer is
accessed while detached. A separate UTF-8 writer specialization preserves the
0.1.7 byte/ASCII hot path. Native-width safe fields validate and copy together;
controls, quotes, backslashes, surrogates and separators retain the shared escaper.

Checked growth and the 0.1.7 conservative output proof apply in native units;
caps still count Unicode characters. Width is validated independently of the hint;
the BMP transport rejects unescaped astral values rather than splitting them.
Malformed token arenas and invalid Unicode remain errors. General snapshots,
explicit limits, sorted/skipped keys and cooperative async keep their existing
policy. Pending-ancestor ownership, native/default callbacks, GC/reentry and error
identity are unchanged.

Matched `dumps` medians in microseconds, macOS arm64 / CPython 3.15.3:

| Payload | 0.1.7 code baseline | 0.1.8 candidate |
| --- | ---: | ---: |
| 100 entities, ASCII control | 76.79 | 77.53 |
| 100 entities, accented text | 92.23 | 75.68 |
| 1,000 entities, accented text | 885.70 | 720.42 |
| 1,000 entities, CJK text | 976.18 | 756.33 |
| 1,000 entities, emoji | 1003.01 | 893.39 |
| 1,000 entities, native values + accents | 1038.74 | 875.92 |
| 200 fields, 650 accented characters each | 608.00 | 107.87 |
| One 100,000-character accented field | 197.26 | 60.11 |
| Small accented response | 1.62 | 1.58 |

Five alternating samples. Accented pages take about 18–19% less time, CJK pages
22–23% less, and the 1,000-entity emoji page 11% less. ASCII controls are unchanged
at 1,000 entities and about 1% slower at 100; small-response gains are only a few
percent. The baseline uses 0.1.7 code with version metadata advanced to 0.1.8
before building. These fresh measurements include the MSVC portability fix.

The [before](../benchmarks/results/unicode-encoding-0.1.8-before.json) and
[after](../benchmarks/results/unicode-encoding-0.1.8-after.json) reports retain all
137 variants, raw samples, calibration counts, compatibility decisions, fixture
hashes and measured identities. Redacted API build logs identify the
[baseline](../benchmarks/results/unicode-encoding-0.1.8-before-build.txt) and
[candidate](../benchmarks/results/unicode-encoding-0.1.8-after-build.txt). Diagnostic
[baseline](../benchmarks/results/unicode-encoding-0.1.8-phases-before-build.txt) and
[candidate](../benchmarks/results/unicode-encoding-0.1.8-phases-after-build.txt)
logs include the actual build-time transport flag.

One accented field in the first/last entity now takes 714.72 /
740.07 µs at 1,000 entities, against 743.07 µs for ASCII-only data.
There is no material whole-page UTF-8-decoding penalty for these text cases.
The all-accented page is 720.42 µs; Python's native-width constructor
can identify a non-ASCII result early. These position differences do not indicate
graph traversal restarting.

Byte output remains a gap: the accented 1,000-entity page takes
757.09 µs against MeteorJSON's 268.40 µs.
`dumps_bytes`, ASCII escaping, explicit-limit general paths, decoding and type
policies are not accelerated by the new text transport. Tiny responses move only
a few percent. Native BMP/astral buffers also widen ASCII
regions of a graph, which can increase peak storage; full-suite memory probes
below quantify this independently. Focused timing does not measure memory, HTTP
throughput, or other-runtime/platform performance.

On macOS arm64, `.venv/bin/python tools/verify.py` passed all **229 root tests**,
benchmark smoke, independent C++14 builds/tests, sdist/wheel builds, strict archive
and metadata checks, and both fresh wheel/source installation suites. The new
Unicode module is included in installed-artifact semantic checks. The built
sdist README/PKG-INFO and wheel METADATA exactly match the approved README after
line-ending normalization; imports resolved to the intended facade and extension.

Seven new Python regressions cover all Unicode widths and growth boundaries,
early/late and escaped-only characters, formatting/character limits, string
subclasses, default/native callbacks that mutate parents/reenter/collect/raise,
Unicode dataclass field names and sync/async spelling/limit parity. Expanded native
differential checks validate Latin-1/BMP output against the Unicode renderer,
reject invalid width/Unicode/ASCII data independently of hints, and exercise
20,000 seeded Unicode/options cases with exact and undersized limits.

A separate CPython 3.12.8 tree and an instrumented binding build each passed all
229 root tests with import identity checked. Clang ASan/UBSan parser/encoder
checks passed, including 80,000 seeded parser fuzz/mutation cases. No sanitizer
diagnostics occurred. LeakSanitizer was disabled for the unsanitized host Python;
an external helper propagates the ASan runtime to subprocess tests without
changing measured source files. Bounded checks do not exhaustively test allocation
failure or establish other-platform support.

README freshness, actionlint, offline repository links/fragments and
`git diff --check` pass. The
[verification record](../benchmarks/results/unicode-encoding-0.1.8-verification.json)
retains tested source/test/tool hashes, successful raw log digests and local
artifact hashes. These local checks are separate from the successful PR CI,
tagged runtime/wheel matrix and both five-architecture index installation suites;
see [release evidence](releasing.md#published-stable-release--018).

To reproduce, force a build and retain a new output for each source variant:

```sh
.venv/bin/python setup.py build_ext --inplace --force > /tmp/unicode-build.txt 2>&1
.venv/bin/python benchmarks/unicode_encoding.py --label v0.1.8-after --build-log /tmp/unicode-build.txt --meteorjson --output /tmp/unicode-after.json
.venv/bin/python benchmarks/build_unicode_phases.py --native-text --output /tmp/unicode-phases
/tmp/unicode-phases "$PWD" 1000/latin1
```

Use the same frozen harness/dependency on the baseline source, omit
`--native-text` for its phase build, and retain each raw build log. The diagnostic
needs a Unix-like C++14 compiler and the current Python's embedding library;
only macOS / CPython 3.15.3 was measured. For a separate profile replace `--output`
with `--profile 1000/latin1 --seconds 120`, then
`sample PID 4 1 -file /tmp/unicode-profile.txt`. Profile outside timing/build/test
runs. hs-utils should rerun ASCII/accented/CJK/emoji controls, first/last Unicode
probes, plain/native pages and its saturated/single-client endpoints. This
repository has not rerun that HTTP workload.

## 0.1.8 candidate

**Released as tag `v0.1.8`.** Publication and tagged verification are recorded in
[release evidence](releasing.md#published-stable-release--018). The fresh full default suite
uses all eight pinned libraries, 100,000-value large fixtures, five timing rounds,
50 ms target batches and three isolated memory probes per row. All 368 rows
supply the [0.1.8 README comparison](https://github.com/thomaspsk/cjson5/blob/v0.1.8/README.md#018-comparison).
The [reviewed report](../benchmarks/results/v0.1.8-2026-12-22.json) records
18:08–18:15 UTC on 2026-12-22, CPython 3.15.3 / macOS arm64 and the dirty final
candidate based on `8a437a0`, including the MSVC portability fix.
Source/build/reference/harness hashes were captured before
timing and verified unchanged afterward. The extension hash matches the focused
after report. The [forced build log](../benchmarks/results/unicode-encoding-0.1.8-after-build.txt)
retains actual compiler invocations with local paths redacted. Every source/output
fingerprint matches the historical 0.1.7 report across all five samples of all
368 rows; this identity check does not establish cross-run speed differences.

References remain stdlib json 3.15.3, MeteorJSON/orjson 3.13.0, ujson 6.1.0,
python-rapidjson 1.26, msgspec 0.23.0 and pyjson5 2.0.1. For 10,000 ordinary nested
records, the current UTF-8 adapter measures 5.11 ms against MeteorJSON's 2.16 ms
and stdlib's 8.88 ms. Byte decoding is 10.01 / 6.58 / 12.27 ms respectively;
decoding code is unchanged. This cross-library adapter uses text plus UTF-8
conversion for cjson5; direct `dumps_bytes` and native-width text are measured
separately above. Ordinary records are ASCII and do not target this optimization.

Native-width output can increase peak storage on sparse Unicode: a BMP/astral
character also widens ASCII regions of its native output buffer. In the full
Unicode-string case, text peak is 72.66 MiB against 70.80 MiB in the historical
0.1.7 run; retained text remains 6.06 MiB. The UTF-8 adapter peaks at 72.47 versus
71.00 MiB, retaining the same 1.90 MiB of bytes. Long-string text peak is 55.14
versus 53.36 MiB, with retained text unchanged at 4.96 MiB. These are independent
whole-process probes including the interpreter, input and allocator variation;
they are not matched memory deltas or a uniform memory guarantee. No memory
reduction is claimed. Every raw peak/retained sample is retained in the report.
Timing, memory, profiling, builds and verification ran separately.

## 0.1.7 baseline encoding

**Released as tag `v0.1.7`.** Publication and tagged verification are recorded in
[release evidence](releasing.md#published-stable-release--017). Profiling the plain 1,000-entity
response separated actual binding traversal from native rendering. Before the
change, medians were 346.00 µs traversal, 639.72 µs rendering and 987.27 µs
combined. Afterward they were 340.54, 362.75 and 714.33 µs respectively: rendering
took 43% less time, while traversal was essentially unchanged. The standalone
[phase driver](../benchmarks/encoder_phases.cpp) embeds CPython and calls the
actual binding copier and native renderer. Rendering reuses a prebuilt owned
document; combined measurements construct/destroy it per call. Facade argument
parsing and Python result transport are excluded, so phase sums are diagnostic.
API timings below establish the user-visible improvement.

Four-second macOS native profiles at one millisecond intervals identified string
quoting, memory copies and repeated string/output accounting as the main rendering
work. The [profile summary](../benchmarks/results/baseline-encoding-0.1.7-profile.json)
retains raw profile digests, extension identity and self samples. Sampling
frequencies are diagnostic, not elapsed-time speedup ratios. The
[phase report](../benchmarks/results/baseline-encoding-0.1.7-phases.json) retains
five calibrated alternating samples for eight cases, source/driver hashes and
binary/build digests. Redacted [before](../benchmarks/results/baseline-encoding-0.1.7-phases-before-build.txt)
and [after](../benchmarks/results/baseline-encoding-0.1.7-phases-after-build.txt)
logs retain actual compiler invocations.

Eligible compact builtin rendering now proves a conservative output budget once:
six units per ASCII input byte, twelve per wide character and sixty-four per
token cover escaping, numeric spelling, delimiters and separators. Checked
division/subtraction prevents overflow. Pretty output, bare keys, long separators
and budgets that cannot prove the configured cap retain per-write checks.
Token kinds/counts, arena boundaries, Unicode validity and final consumption
checks remain active. The prechecked UTF-8 writer fills initialized owned
`std::string` storage with checked geometric growth and a separate produced
prefix. ASCII validation and copying happen together; a quoted field commits
only after validation, otherwise the shared escaper overwrites its tentative
suffix. Finishing shrinks and moves the owned string. No writes target reserved
but uninitialized capacity.

The Python traversal, strong-reference callback protection and GIL boundary are
unchanged. The renderer receives owned native buffers only. Default hooks,
mutable UUID lookup, timezone callbacks, parent mutation, GC/reentry and error
identity keep the existing semantics. Cooperative rendering retains its checked
cancellation policy. The first/last UUID tests retain the single traversal:
a last UUID measures 764.08 µs against 761.44 µs plain at 1,000 entities.

The [frozen API harness](../benchmarks/baseline_encoding.py) has 23 fixtures and
115 timed variants: native/plain-configured `dumps` and `dumps_bytes`, plus pinned
MeteorJSON where compatible. Five calibrated 50 ms samples alternate case order.
Payload construction and oracle formatting occur outside timing. All outputs
match the Python JSON oracle; compatible bytes also match MeteorJSON 3.13.0.
The immutable baseline uses the 0.1.6 implementation from `0e3804d`, with version
metadata advanced to 0.1.7 before building. The candidate is the working diff on
that commit. Both use CPython 3.15.3 on macOS arm64 / M1 Max 64 GB. Before/after
harness and fixture hashes match. Timing, builds, tests and profiles ran
separately. Historical reports have not been relabelled.

Matched `dumps` medians in microseconds, macOS arm64 / CPython 3.15.3:

| Payload | 0.1.6 code baseline | 0.1.7 candidate |
| --- | ---: | ---: |
| Plain 100-entity page | 105.70 | 80.13 |
| Plain 1,000-entity response | 1043.83 | 761.44 |
| 1,000 entities, UUID last | 1040.93 | 764.08 |
| 100 entities, 400 native values | 124.76 | 94.88 |
| 1,000 entities, accented names | 1178.51 | 905.96 |
| 1,000 entities, escaped text | 2437.69 | 2062.55 |
| 2,000 short escaped strings | 116.99 | 90.60 |
| Small plain response | 1.36 | 1.32 |
| Native UTC log line | 2.52 | 2.43 |

Five alternating samples. Plain pages take 24–27% less time, fully typed pages
23–24% less, and escaped workloads 15–23% less. Tiny-call changes are only a few
percent; they do not establish a reliable HTTP improvement. The baseline uses
0.1.6 code with version metadata advanced to 0.1.7 before building.

The [before](../benchmarks/results/baseline-encoding-0.1.7-before.json) and
[after](../benchmarks/results/baseline-encoding-0.1.7-after.json) reports retain all
raw samples, calibration counts, compatibility checks, source/extension hashes
and raw build-log digests. Redacted API build logs are retained for the
[baseline](../benchmarks/results/baseline-encoding-0.1.7-before-build.txt) and
[candidate](../benchmarks/results/baseline-encoding-0.1.7-after-build.txt).

Matched direct-byte medians still show a baseline gap: a plain 100-entity page
takes 76.94 µs against MeteorJSON's 34.11 µs (2.26×), and the fully typed
page takes 92.50 / 56.32 µs (1.64×). The native log line is 2.45 / 0.32 µs;
per-call overhead remains significant.

Accented names are faster in absolute time, but their relative cost remains:
905.96 µs versus 758.21 µs for the matched ASCII control at 1,000 entities,
about 19.5% extra. Small responses and native log lines move only a few percent.
These results do not establish HTTP throughput or other-platform performance.
Decoding, datetime.time/Enum support, nonfinite numbers and large-integer policies
are unchanged. Focused timing does not measure memory; the full suite below
measures process peaks and retained results independently.

On macOS arm64, `.venv/bin/python tools/verify.py` passed all **222 root tests**,
benchmark smoke, independent C++14 builds/tests, sdist/wheel builds, archive and
strict metadata checks, and both fresh wheel/source installation suites. Imports
resolved to the intended facade and extension. The wheel METADATA, sdist
PKG-INFO and sdist README exactly match the approved README after normalizing
line endings. Five new Python regressions cover growth/escaping boundaries,
tentative suffix recovery, Unicode character caps, seeded graph equivalence and
large native callbacks that mutate parents, reenter, collect and raise.

A separate CPython 3.12.8 source tree passed all 222 root tests. Clang ASan/UBSan
native parser/encoder checks passed, including 80,000 seeded parser fuzz/mutation
cases and expanded encoder boundary/limit differential checks. A disposable
instrumented binding build passed all 222 root tests with import identity checked;
no sanitizer diagnostics occurred. LeakSanitizer was disabled for the unsanitized
host Python. An external helper propagates its ASan runtime to subprocess tests
without changing measured source files. The disposable runner initially lacked
the repository root on its import path; adding it allowed full discovery.

README freshness, actionlint, offline repository links/fragments and
`git diff --check` passed. The
[verification record](../benchmarks/results/baseline-encoding-0.1.7-verification.json)
retains tested source/test hashes, raw log digests and local artifact hashes.
These local checks are separate from the successful PR CI, tagged runtime/wheel
matrix and both five-architecture index installation suites; see
[release evidence](releasing.md#published-stable-release--017).

To reproduce after a forced build, retain a new report for each source variant:

```sh
.venv/bin/python setup.py build_ext --inplace --force > /tmp/baseline-build.txt 2>&1
.venv/bin/python benchmarks/baseline_encoding.py --label v0.1.7-after --build-log /tmp/baseline-build.txt --meteorjson --output /tmp/baseline-after.json
.venv/bin/python benchmarks/build_encoder_phases.py --output /tmp/encoder-phases
/tmp/encoder-phases "$PWD" 1000/plain
```

The phase builder requires a Unix-like C++14 compiler and the current Python's
embedding library. Use the same frozen tools/fixtures on the baseline source.
For a separate native profile use `--profile 1000/plain --seconds 120` instead of
`--output`, then `sample PID 4 1 -file /tmp/baseline-profile.txt`. Omit
`--meteorjson` when only cjson5 is installed. hs-utils should rerun plain/typed
100/1,000-entity pages, first/last UUID controls, accented text and the log line,
using its existing saturated and single-client protocol.

## 0.1.7 candidate

**Released as tag `v0.1.7`.** Publication and tagged verification are recorded in
[release evidence](releasing.md#published-stable-release--017). The fresh full default suite
uses all eight pinned libraries, 100,000-value large fixtures, five timing rounds,
50 ms target batches and three isolated memory probes per row. All 368 rows
supply the retained historical comparison; the current README uses 0.1.10.
The [reviewed report](../benchmarks/results/v0.1.7-2026-12-22.json) records
00:28–00:35 UTC on 2026-12-22, CPython 3.15.3 / macOS arm64 and the dirty
candidate based on `0e3804d`. Source/build/reference/harness hashes were captured
before timing and verified unchanged afterward; the report retains that snapshot.
The extension hash matches the focused after report. The
[forced build log](../benchmarks/results/baseline-encoding-0.1.7-after-build.txt)
retains actual compiler invocations with local paths redacted. All source/output
fingerprints match the historical 0.1.6 report across every sample in all 368
rows. This identity check does not establish cross-run speed changes.

References remain stdlib json 3.15.3, MeteorJSON/orjson 3.13.0, ujson 6.1.0,
python-rapidjson 1.26, msgspec 0.23.0 and pyjson5 2.0.1. For 10,000 ordinary
nested records, the current UTF-8 encode adapter measures 5.10 ms against
MeteorJSON's 2.14 ms and stdlib's 8.95 ms. Byte decoding is 10.10 / 6.46 / 12.17 ms
respectively; decoding code is unchanged. The adapter retains text-to-UTF-8
conversion for cjson5; focused direct-byte timing above uses `dumps_bytes`.

Memory is a tradeoff: initialized writable slack can touch more pages than
`std::string::reserve` alone. For the records UTF-8 adapter, whole-process peak
is 48.55 MiB versus 47.95 MiB in the historical 0.1.6 run, while retained output
remains 1.21 MiB. Numeric-array text peak is 57.77 versus 54.61 MiB. These separate
process measurements include the interpreter/input/temporary objects and allocator
variation; they are not matched memory deltas or proof of a uniform increase.
No memory reduction is claimed. The raw report retains every peak and retained
sample. Timing, memory, profiling and verification did not overlap.

## 0.1.6 mixed-graph encoding

**Released as tag `v0.1.6`.** Publication and tagged verification are recorded in
[release evidence](releasing.md#published-stable-release--016). The
[frozen harness](../benchmarks/mixed_encoding.py) measures otherwise identical
100/1,000-entity graphs with no native values, one UUID first or last, a wrapper
datetime after all rows, or UUID + two UTC datetimes + date in every row. Each
entity has a 650-character ASCII description and ordinary scalar/list fields.
Fixed native values keep the first/last/control wire output identical; this is a
traversal experiment, not a new per-value formatting workload. A separate log
fixture contains one UTC datetime. Payload construction and oracle formatting
are outside the timings. Five calibrated 50 ms samples alternate case order.
Every `dumps` and `dumps_bytes` result matches stdlib JSON over Python ISO/UUID
strings. All 14 fixtures also match the pinned MeteorJSON 3.13.0 byte output
with compatible flags before reference timing is enabled.

The baseline is the published 0.1.5 implementation copied from commit `7ac862b`,
with `project.version` advanced to 0.1.6 before building. The after build measures
this candidate's working diff on the same commit; retained per-file and extension
hashes distinguish them. Both use CPython 3.15.3 on the same macOS arm64 / M1 Max
64 GB host. The immutable baseline source copy and final candidate run separately,
without simultaneous builds, tests, profiles or other benchmark processes. No old
report has been relabelled.

Matched `dumps` medians in microseconds on macOS arm64 / CPython 3.15.3:

| Payload | 0.1.5 code baseline | 0.1.6 candidate |
| --- | ---: | ---: |
| 100 entities, plain | 103.18 | 105.78 |
| One UUID, first entity | 151.81 | 106.69 |
| One UUID, last entity | 184.40 | 107.27 |
| One datetime after the page | 186.04 | 107.44 |
| 100 entities, 400 native values | 163.08 | 122.92 |
| 1,000 entities, UUID last | 1761.82 | 1029.69 |
| 1,000 entities, 4,000 native values | 1603.03 | 1189.94 |
| Native UTC log line | 3.06 | 2.49 |

Five alternating samples; all outputs match the Python oracle and the pinned
MeteorJSON byte reference. Plain configured pages measured about 3–4% slower;
mixed pages improved by 25–42% depending on native-value count and placement.
The native log line improved by 19%. The baseline uses 0.1.5 code with version
metadata advanced to 0.1.6 before building; historical reports are unchanged.

The 100-entity plain page contains 90091 UTF-8 bytes. Its one-UUID variants
now take approximately the same time regardless of placement, about 1–2% above
the new plain baseline. At 1,000 entities they are also within 2%. A wrapper
datetime adds no material full-graph penalty. Fully typed graphs retain real
per-value work: 123 / 1,190 µs for 100 / 1,000 entities, versus 106 / 1,038 µs
for their plain controls. The configured plain page itself measured 3–4% slower
than before; key prevalidation and the continuation-capable frame state have a
cost, even though enabling unused flags still creates no conversion policy.
The log's preformatted control measured 1.57 µs, so native setup still matters
on tiny calls. These are encoding-time reductions, not HTTP throughput claims.

The [before](../benchmarks/results/mixed-encoding-0.1.6-before.json) and
[after](../benchmarks/results/mixed-encoding-0.1.6-after.json) reports retain
all 70 timed variants, five raw samples each, calibration counts, fixture/harness
hashes, source/native hashes and raw build-log digests. Companion
[baseline](../benchmarks/results/mixed-encoding-0.1.6-before-build.txt) and
[candidate](../benchmarks/results/mixed-encoding-0.1.6-after-build.txt) build logs
redact local paths; their raw digests refer to the unredacted originals.

Four-second native profiles at one millisecond intervals show both
`copy_builtins` and `copy_converted`, plus `PyDict_Items` allocation, in the old
last-UUID path. The final profile contains the single `copy_mixed` traversal,
with neither old traversal nor `PyDict_Items`/`PyList_AsTuple` in its sampled
call graph. Rendering and string copying now lead the self samples.
[Redacted stack summaries](../benchmarks/results/mixed-encoding-0.1.6-profile.json)
retain raw profile digests, thread sample counts and measured extension identity.
Sampling distributions diagnose work; they are not elapsed-time speedup ratios.

The fix keeps the native token prefix and resolves conversion policy lazily.
Before a callback can execute, active parents/current values and their remaining
slots become strongly owned without Python allocations. Future containers stay
on the ordinary traversal. Exact date/naive/UTC formatting and ordinary UUID
member lookup need no additional protection; mutable UUID dispatch/descriptor
checks are repeated per value. Custom UUID properties/attribute access, timezone
methods, dataclass descriptors and default hooks retain their callbacks and
exception identity. Dictionary keys are validated/converted before children.
Owned conversion values remain alive until copying completes, preventing
finalizers from invalidating borrowed frames. Sorting, skipped keys, explicit
limits and cooperative async conversion keep the general policy.

On macOS arm64, the shared verifier passed all **217 root tests**, benchmark
smoke, independent C++14 builds/tests, sdist/wheel and strict metadata checks,
and fresh wheel/source installation suites. Imports resolved to the intended
checkout facade and extension. The built sdist README and wheel METADATA exactly
match the approved README after line-ending normalization. A separate CPython
3.12.8 tree passed all 217 root tests, exercising the older public UUID integer
export path. Fourteen new mixed-graph regressions cover one traversal/lazy setup,
early/late natives, key-first validation, sparse dictionary cursors, GC/reentry,
parent mutation, mutable UUID dispatch, error identity, finalizers, numeric
policies, cycle/depth/replacement guards and the existing skipped-key shortcut.

Clang ASan/UBSan parser/encoder checks passed, including 80,000 seeded parser
fuzz/mutation cases. A disposable instrumented binding build passed all 217 root
tests with its facade/native import paths checked. LeakSanitizer was disabled
for the unsanitized host Python; an external sitecustomize helper re-exported
the ASan runtime for subprocess tests without altering measured source inputs.
No sanitizer diagnostics occurred. README freshness, actionlint, repository
offline links/fragments and `git diff --check` passed. The
[verification record](../benchmarks/results/mixed-encoding-0.1.6-verification.json)
retains tested source hashes, raw log digests and local artifact hashes. These
local checks are separate from the tagged runtime/wheel matrix and both
five-architecture index installation suites, which also passed; see
[release evidence](releasing.md#published-stable-release--016).

Matched byte medians still show significant gaps: the plain page is 102.44 µs
against MeteorJSON's 33.49 µs; the fully typed page is 120.88 / 56.99 µs; the
native log line is 2.50 / 0.32 µs. Date/time/UUID formatting, baseline traversal
and output construction still cost time. This change does not optimize non-ASCII
strings or decoding, add time/Enum support, or change nonfinite/large-integer
policies. The focused experiment does not measure peak/retained memory, HTTP
capacity or other-runtime performance. The full suite below independently
measures process peak and retained results for its ordinary-data workloads.

To reproduce after a forced build, use a new output for each variant:

```sh
.venv/bin/python setup.py build_ext --inplace --force > /tmp/mixed-build.txt 2>&1
.venv/bin/python benchmarks/mixed_encoding.py --label v0.1.6-after --build-log /tmp/mixed-build.txt --meteorjson --output /tmp/mixed-after.json
```

Use the same frozen harness and flags on the baseline source copy. For a separate
native profile, use `--profile 1000/last_uuid --seconds 120` in place of `--output`,
then `sample PID 4 1 -file /tmp/mixed-profile.txt`. Omit `--meteorjson` if only
cjson5 is installed. hs-utils should rerun the early/late/wrapper probes, typed
100/1,000-entity endpoints and native log case with their existing saturated and
single-client protocol; this repository has not rerun their HTTP workload.

## 0.1.6 candidate

**Released as tag `v0.1.6`.** Publication and tagged verification are recorded in
[release evidence](releasing.md#published-stable-release--016). The fresh full default suite
uses the pinned eight libraries, 100,000-value large fixtures, five timing rounds,
50 ms target batches and three isolated memory probes per row. All 368 rows
supply the retained historical comparison; the current README uses 0.1.7.
The [reviewed report](../benchmarks/results/v0.1.6-2026-12-21.json) records
21:40–21:47 UTC on 2026-12-21, CPython 3.15.3 / macOS arm64 and the dirty
candidate based on `7ac862b`. A source/build/reference/harness hash snapshot was
captured before timing and checked unchanged afterward; the report retains it.
[Actual native build commands](../benchmarks/results/mixed-encoding-0.1.6-after-build.txt)
retain the forced build with local paths redacted. The extension hash matches
the focused after report. All 368 source/output fingerprints match the historical
0.1.5 suite across every timing sample; this is not a cross-run speed comparison.
References remain stdlib json 3.15.3, MeteorJSON/orjson 3.13.0, ujson 6.1.0,
python-rapidjson 1.26, msgspec 0.23.0 and pyjson5 2.0.1. The full report includes
peak-process and retained-result measurements under its existing protocol;
these ordinary-data cases do not measure native-callback snapshot memory.
The generated README table and its version/input freshness check pass.

## 0.1.5 native-type encoding

**Released as tag `v0.1.5`.** The frozen
[native-type harness](../benchmarks/native_types.py) measures encoding separately
from payload construction and oracle formatting. Arrays contain 2,000 distinct
datetimes/dates or full-width UUIDs; the response contains 100 records with
UUID, UTC and naive datetime fields. Every native/string-control and str/bytes
output is checked against Python ISO/UUID spelling before timing. Five samples
alternate case order with calibrated 50 ms batches. Imports, fixture creation,
calibration and validation are excluded. Timings, profiling, builds and tests
run separately on the same macOS arm64 host.

The baseline is the published 0.1.4 implementation with metadata advanced to
0.1.5 before building. All variants identify actual version 0.1.5 and source
commit `62e96b0`, with dirty state and per-file hashes identifying each variant.
No historical report is relabelled. CPython 3.15.3 and 3.12.8 use separate
extensions/environments; comparisons below stay within each runtime.

Native `dumps`, medians in microseconds; 2,000 values except where noted:

| Case | Before | ASCII storage only | Native formatting | Final, with fixed-zone cache |
| --- | ---: | ---: | ---: | ---: |
| Naive datetime | 605.14 | 598.36 | 191.06 | 190.13 |
| UTC datetime | 778.54 | 781.04 | 215.63 | 215.44 |
| UTC, seconds/Z | 493.58 | 505.49 | 169.60 | 169.92 |
| Shared fixed-offset datetime | 1189.14 | 1218.23 | 467.67 | 211.17 |
| Custom fractional-second offset | 2634.30 | 2445.05 | 1494.49 | 1509.61 |
| Date | 280.18 | 282.03 | 124.75 | 124.34 |
| UUID | 900.30 | 600.10 | 203.87 | 206.62 |
| 100 typed records | 179.54 | 167.50 | 91.99 | 92.38 |
| Small UUID/UTC response | 3.81 | 3.53 | 2.97 | 2.95 |
| UUID keys / naive values | 1693.01 | 1417.21 | 598.38 | 603.78 |

Four-second native `sample` profiles at one millisecond intervals identified
stdio formatting (`__vfprintf`, `__sfvwrite`, `snprintf`) as the leading datetime
cost. UUID stacks showed Python hex-format parsing/conversion, UTF-32 appends,
wide quoting and UTF-8 copying. The first change keeps all generated native
strings in ASCII storage. The next uses a bounded decimal writer and direct
UUID byte-to-hex output, with validated per-call attribute names. The remaining
fixed-offset profile showed repeated CPython timezone-method dispatch. A
one-entry, strongly owned per-call cache now reuses only exact immutable
`datetime.timezone` offsets. Custom `tzinfo` callbacks, including stateful and
fold-dependent methods, still execute for each value.

After profiles no longer show the original stdio and Python hex/UTF-32 paths
among the leading costs. Native conversion/traversal, integer byte export and
rendering remain significant. [Redacted profiles](../benchmarks/results/native-types-0.1.5-profile.json)
retain raw digests, measured extension hashes and stack counts; sampling
distributions are diagnostic and are not elapsed-time speedup estimates.

CPython 3.14+ uses [public bounded integer-byte export](https://docs.python.org/3.14/c-api/long.html#c.PyLong_AsNativeBytes)
with explicit negative/truncation checks. CPython 3.11–3.13 uses public
integer shift/mask/conversion operations on an exact base int, without private
integer layouts or subclass arithmetic. Independent CPython 3.12.8 measurements
exercise this older-runtime implementation:

| CPython 3.12 native dumps | Before µs | After µs |
| --- | ---: | ---: |
| Naive datetime | 602.00 | 187.85 |
| UTC datetime | 782.37 | 210.89 |
| Fixed-offset datetime | 1232.71 | 211.33 |
| UUID | 931.89 | 244.50 |
| 100 typed records | 183.06 | 94.53 |

CPython 3.15 reports retain [before](../benchmarks/results/native-types-0.1.5-before.json),
[ASCII-only](../benchmarks/results/native-types-0.1.5-ascii.json),
[formatted](../benchmarks/results/native-types-0.1.5-formatted.json) and
[final](../benchmarks/results/native-types-0.1.5-after.json) samples. CPython
3.12 has independent [before](../benchmarks/results/native-types-0.1.5-python312-before.json)
and [after](../benchmarks/results/native-types-0.1.5-python312-after.json) reports.
Each contains five samples per timed case, loop counts, matching output/harness
hashes, source/native hashes and actual build-log digests. Companion redacted
build logs retain the actual compiler commands; raw logs/profiles stay outside
the repository. The formatted intermediate report's original label is retained.

The matched MeteorJSON 3.13.0 byte cases use the same preconstructed values and
compatible formatting flags. Final cjson5 / MeteorJSON medians include UTC
212.61 / 210.88 µs, fixed offset 210.27 / 214.81 µs, UUID 203.43 / 88.21 µs,
naive datetime 186.20 / 40.31 µs and the typed page 90.68 / 32.27 µs. These
case-specific results do not establish general parity. The custom offset
fixture includes offset seconds and microseconds, and MeteorJSON emits different
text; the report explicitly records that case as not timed for the reference.
String controls remain similar across builds. Peak/retained memory, HTTP
throughput and other runtime/platform performance were not measured.

Focused acceptance covers ordinary and pickle-state fields, all timestamp
flags, signed/fractional offsets, 128-bit boundaries, malformed UUID values,
integer-subclass overrides, callback mutation/reentry/errors, concurrent calls,
formatting/limits and sync/async parity. On macOS arm64, root discovery passed
all 193 tests on CPython 3.15.3 and 3.12.8, including nine focused formatting
tests. The 3.15 shared verifier (`.venv/bin/python tools/verify.py`) passed:
checkout imports, benchmark smoke, independent native build/tests, sdist/wheel
validation and fresh wheel/source installation suites. Both imports resolved
to the intended checkout; the 3.12 run used its separate source/build tree.
Native Clang ASan/UBSan parser/encoder checks passed, including 80,000 seeded
parser fuzz/mutation cases. A disposable 3.15 ASan/UBSan binding build passed
all 193 tests with its instrumented import paths checked; LeakSanitizer was
disabled for the unsanitized host Python. The macOS Python parent re-exported
the ASan runtime for subprocess tests, as described in
[verification](verification.md#additional-checks-by-change). No sanitizer
diagnostics occurred. The changed-document offline link/fragment check and
`git diff --check` passed. These are local checks of this working diff;
the complete tagged runtime/platform matrix and both index installation suites
passed separately. See [release evidence](releasing.md#published-stable-release--015).

Repeat after building each variant, using a fresh output path:

```sh
.venv/bin/python setup.py build_ext --inplace --force > /tmp/native-build.txt 2>&1
.venv/bin/python benchmarks/native_types.py --label v0.1.5-before --build-log /tmp/native-build.txt --meteorjson --output /tmp/native-before.json
# Apply the implementation, rebuild, then use a new label/output path.
.venv/bin/python benchmarks/native_types.py --label v0.1.5-after --build-log /tmp/native-build.txt --meteorjson --output /tmp/native-after.json
```

Omit `--meteorjson` for cjson5-only checks. For a separate macOS native profile,
use `--profile uuid --seconds 20` (or a datetime case) instead of `--output`,
then `sample PID 4 1 -file /tmp/native-profile.txt` with the printed PID.

## 0.1.4 response encoding

**Released as tag `v0.1.4`.** These focused measurements cover
synchronous response encoding, not HTTP throughput or a comparison with
MeteorJSON. That release's full eight-library run is the
[0.1.4 candidate report](#014-candidate).

The frozen [response harness](../benchmarks/response_encoding.py) uses public
synthetic graphs, `ensure_ascii=False`, `allow_nan=False` and compact separators.
The plain page is 84,291 UTF-8 bytes; the large response is 843,891 bytes.
It also covers native datetime/UUID values, escaped ASCII and Unicode text.
Every output is checked against stdlib JSON before timing. String and bytes
outputs have the same expected UTF-8 hash across all three builds.

Measurements ran sequentially on macOS arm64, CPython 3.15.3 and AppleClang 21,
with normal extension builds. Payload construction, validation, imports and
calibration are excluded. Five samples alternate case order, using calibrated
50 ms batches. Medians below are microseconds for `dumps`; reports retain
the corresponding `dumps_bytes` cases, raw samples, loop counts, workload,
harness/source/native hashes, version, source commit and dirty state.

| Operation | Baseline µs | Flag fix only µs | Complete change µs |
| --- | ---: | ---: | ---: |
| Small, flags off | 1.25 | 1.23 | 1.24 |
| Small, native_types | 2.27 | 1.27 | 1.28 |
| Small, non_str_keys | 2.28 | 1.27 | 1.28 |
| Plain page, flags off | 250.13 | 248.77 | 85.30 |
| Plain page, native_types | 293.86 | 249.39 | 86.07 |
| Plain page, non_str_keys | 291.24 | 249.41 | 85.66 |
| Large response, flags off | 2478.34 | 2470.36 | 825.73 |
| Large response, both flags | 2885.25 | 2483.47 | 822.95 |
| Native datetime/UUID page | 357.11 | 359.37 | 198.52 |
| Escaped ASCII page | 398.57 | 395.24 | 225.49 |
| Unicode page | 379.35 | 379.07 | 365.51 |

The first change tries callback-free exact-builtins traversal before preparing
native conversion policy, even when either option is enabled. Plain pages now
have essentially the same cost with or without those options; tiny calls retain
a small option-dispatch difference. The trial cannot invoke user callbacks.
A graph needing conversion still uses owned parent snapshots, and never
restarts traversal after a callback has run.

A five-second native `sample` profile after the flag fix found wide-string
quoting and its UTF-8 copying children in roughly two-thirds of 3,824 sampled
stacks. Long ASCII fields were expanded to UTF-32, scanned for escaping, then
narrowed back to UTF-8. The second change keeps all ASCII fields in byte
storage and checks bounded chunks with a vectorizable scan. Unescaped runs
use bulk copies; chunks containing controls, quotes or backslashes retain
scalar escaping. The resulting plain page and large response take about
one-third of their flag-free baseline time. This is workload-specific: the
Unicode page improves little, and peak/retained memory was not measured.

The [redacted profile summary](../benchmarks/results/response-0.1.4-profile.json)
retains top self-sample counts and raw profile digests, without process addresses
or host paths. In the second five-second profile, the original wide-string
quoting/copying functions no longer appear among the top self-samples; string
token dispatch and copying remain significant. Sample distributions are not
used as elapsed-time speedup measurements.

The [baseline](../benchmarks/results/response-0.1.4-before.json),
[flag-only](../benchmarks/results/response-0.1.4-flags.json) and
[complete](../benchmarks/results/response-0.1.4-after.json) reports all identify
the actual locally built version as 0.1.4. They are dirty variants of source
commit `328a8b0`, with per-file hashes identifying the measured implementation.
The baseline uses that commit's library code with the version advanced;
the intermediate changes only `_configured_encode`, and the complete build
also changes native ASCII storage/rendering. Build commands and log digests
are retained; raw logs remain outside the repository. The baseline/flag-only
extension was built by editable installation; the native change used a forced
`setup.py build_ext --inplace --force` build with the same backend defaults.

To repeat each variant, select a fresh report path after building that variant:

```sh
.venv/bin/python -m pip install --no-build-isolation --no-deps -e .
.venv/bin/python benchmarks/response_encoding.py --label v0.1.4-before --output /tmp/response-before.json
# Apply the change, rebuild native code, and use a new output filename.
.venv/bin/python setup.py build_ext --inplace --force
.venv/bin/python benchmarks/response_encoding.py --label v0.1.4-after --output /tmp/response-after.json
```

On macOS, run the harness with `--profile 30` instead of `--output`, then use
`sample PID 5 1 -file /tmp/response-profile.txt` with the printed PID. Run
profiling separately from timing, builds and tests.

Local correctness checks cover long ASCII keys/values, all controls, DEL, both
quote styles, bare keys, formatting, chunk boundaries, output limits, malformed
native ASCII data, callbacks that mutate parents, shared graphs and sync/async
parity. The 184-test Python suite and native seeded checks passed. Native
parser/encoder and disposable Python bindings also passed ASan/UBSan; binding
tests re-exported the macOS ASan runtime for nested subprocesses. The complete
tagged matrix and both index installation suites passed;
[release evidence](releasing.md#published-stable-release--014) records them
separately. A real hs-utils rerun remains unavailable.

## Run and retain a baseline

Use the [development environment](verification.md), then optionally install
[requirements/benchmarks.txt](../requirements/benchmarks.txt). These reference
versions are separate from the development/CI lock and ordinary verification.

```sh
.venv/bin/python -m pip install -r requirements/benchmarks.txt
.venv/bin/python tools/verify.py
mkdir -p /tmp/cjson5-benchmark
.venv/bin/python setup.py build_ext --inplace --force > /tmp/cjson5-benchmark/build-before.txt 2>&1
.venv/bin/python benchmarks/libraries.py --machine-id m1-max-64g --label before --build-log /tmp/cjson5-benchmark/build-before.txt --output /tmp/cjson5-benchmark/before
```

Replace the machine label with a stable name for your physical runner. On Windows,
use the venv executable described in verification.md, an appropriate temporary
directory and command redirection. Windows reports retained size even though
peak RSS is unavailable and recorded as null.
Portable tooling does not establish new platform evidence.

The full run defaults to count 100,000, five timing samples per row, 50 ms target
batches and three independent memory probes. The initial run took about 8.5 minutes.
Stop other heavy work; do not overlap measurements with builds, tests or profiling.
Each run requires a new or empty directory and writes:

- `results.json`: actual versions, Git commit/status, host/Python/compiler/build
  environment, imports, extension/runner hashes, optional embedded build log,
  workload/output hashes and lengths, timing and memory samples, and capability probes.
- `summary.csv`: library versions, cjson5 version/commit, source/output sizes,
  min/median/max latency, median peak RSS and median retained result size in bytes.

`--build-log` embeds actual build commands and their hash. Without it there is no
actual build-command evidence: sysconfig/compiler metadata cannot prove how an
existing binary was built. Retain the source diff with a dirty run.

Keep raw runs outside the repository. Reports can contain absolute paths,
environment flags, working tree filenames and the entire supplied build log.
The source distribution includes files under `benchmarks/results/`. Review
copies before sharing them. For the published format, shorten import paths,
remove compiler installation directories, retain only clean or dirty Git
status and replace nonempty build environment values with SHA-256 digests.
Omit the build log, retain its original digest and set `metadata_redacted`
to true. Check labels and any separate profiles or build summaries too.
Compare reports with the same treatment. Raw and redacted build environments
will trigger the context check.

For a functional smoke run needing only cjson5 and the standard library:

```sh
.venv/bin/python benchmarks/libraries.py --libraries cjson5 json --case records --case json5_records --count 20 --repeat 1 --target-ms 1 --memory-repeat 1 --output /tmp/cjson5-benchmark/smoke
```

Repeat `--case` or `--operation` to select workloads. `--memory-repeat 0` skips
both peak RSS and retained size. Add `--case singletons` to a selection to
measure an array of one-element lists. This case is opt-in so the default
workloads still match earlier reports.
Missing requested references fail with a hint; unselected packages are never
required. Smoke results validate the tool, not development speed.

## Benchmark the upcoming release

Run release benchmarks on the development/release-preparation branch, with
`project.version` already set to the upcoming version. The recorded 0.1.3
preparation used tag `v0.1.3`; future releases must choose the next unused version
first. Always identify current documentation,
changelog entries, table rows and benchmark labels by that next version, rather
than generic "development" or "Unreleased" labels. Keep publication pending
until verified. Do this before merging the preparation PR or tagging the release;
the updated README and benchmark docs must be included in the built package.

After installing the pinned [reference libraries](../requirements/benchmarks.txt)
and passing the [shared verifier](verification.md), force a local native rebuild
and measure that checkout with the full default suite:

```sh
mkdir -p /tmp/cjson5-release-benchmark
.venv/bin/python setup.py build_ext --inplace --force > /tmp/cjson5-release-benchmark/build.txt 2>&1
.venv/bin/python benchmarks/libraries.py --machine-id m1-max-64g --label "v$(.venv/bin/python tools/check_release.py --print-version)" --build-log /tmp/cjson5-release-benchmark/build.txt --output /tmp/cjson5-release-benchmark/candidate
```

Use your physical runner's machine label and a fresh output directory. Run
timing sequentially without builds, tests or profiling. The report must identify
the upcoming package version, measured commit, clean/dirty state, native hash,
actual build-log digest and pinned reference versions. Keep raw reports outside
the repository and [review/redact copies](#run-and-retain-a-baseline) before
committing them. Update the README's current table, this guide's current results
and history, and the performance overview in the same release PR.

The README's full eight-library comparison must be refreshed even when a PR
also includes a focused before/after section. Before measurement, capture the
input snapshot with `tools.update_readme.input_hashes(Path.cwd())`; it covers
library sources, version/build inputs, reference pins and the full-suite harness.
After measurement, verify those hashes still match and retain the snapshot as
`source_hashes` in the reviewed report. Never compute replacement hashes for a
stale report. Text hashes normalize CRLF to LF so Windows checkout line endings
alone do not invalidate the measurement. Then regenerate and check the current
README comparison:

```sh
.venv/bin/python tools/update_readme.py --report benchmarks/results/REPORT.json
.venv/bin/python tools/update_readme.py --check
```

Use the actual reviewed report filename. The generated block contains the
current version, measured commit/date and all eight nested-record rows. The
check rejects an old version, changed measured inputs, a partial/nondefault
suite and manual table drift. It runs in local verification and maintenance
CI without optional reference dependencies or timing benchmarks. Regression
tests cover those rejection cases. Do not edit the generated table by hand.
Published install commands stay explicitly associated with the published
release; the source candidate is separately labelled unpublished until release
evidence exists.

Use an already published wheel only as a labelled historical baseline. Never
download the upcoming candidate from PyPI to obtain its pre-release measurements,
or change old report labels to the new version. Documentation-only commits after
timing can retain the measured source commit; rerun if library code, build inputs
or the benchmark harness changes. Final release distributions are built after
the reports and documentation are ready. Their later index checks establish
publication/installation evidence separately from these local measurements.

## Compare a candidate

To compare two releases, use separate environments with the same Python
interpreter. Download each wheel once, install that file and keep pip’s
installation report. Start with empty download directories.

```sh
for rc in rc3 rc4; do
  envdir="/tmp/cjson5-$rc"
  .venv/bin/python -m venv "$envdir"
  "$envdir/bin/python" -m pip download --index-url https://pypi.org/simple \
    --only-binary=:all: --no-deps --dest "$envdir/wheels" "cjson5==0.1.0$rc"
  "$envdir/bin/python" -m pip install --only-binary=:all: --report "/tmp/$rc-install.json" \
    "$envdir"/wheels/cjson5-*.whl -r requirements/benchmarks.txt
  "$envdir/bin/python" benchmarks/libraries.py --installed-package \
    --installation-report "/tmp/$rc-install.json" --wheel "$envdir"/wheels/cjson5-*.whl \
    --machine-id m1-max-64g --label "pypi-$rc" --output "/tmp/pypi-$rc-results"
done
```

`--installed-package` checks that the Python package and native extension
come from the same non-editable installation. To identify a specific wheel,
pass both `--installation-report` and `--wheel`. The runner checks the version,
filename and SHA-256 against pip’s report, then compares the archive’s Python
modules and native extension with the installed files. A checkout cannot
claim a wheel. If you omit both files, the report leaves the artifact blank.

Every cjson5 subprocess checks its module hashes against the parent run.
The Git commit identifies the benchmark checkout. The compiler settings
describe the host. For a wheel, use the recorded archive digest to identify
the release build.

After a change, rebuild and rerun using the same references, selections and settings:

```sh
.venv/bin/python setup.py build_ext --inplace --force > /tmp/cjson5-benchmark/build-after.txt 2>&1
.venv/bin/python benchmarks/libraries.py --machine-id m1-max-64g --label after --build-log /tmp/cjson5-benchmark/build-after.txt --output /tmp/cjson5-benchmark/after
.venv/bin/python benchmarks/libraries.py --compare /tmp/cjson5-benchmark/before/results.json /tmp/cjson5-benchmark/after/results.json --comparison-output /tmp/cjson5-benchmark/comparison.json
```

Candidate/baseline latency below 1 means improvement; above 1 means slowdown.
JSON output includes every library, both package versions/commits, output changes
and process peaks. The terminal shows cjson5 timing changes and the change in
retained bytes (after minus before). Negative means smaller. Older reports
still compare, with `n/a` for unavailable retained measurements. Different source hashes,
workload/library selections, result transport types or corpus/protocol versions
reject comparison. Changed encoded spellings/sizes are flagged `output_changed`;
review them before attributing a latency change to the implementation alone.

Changes to Python/OS/CPU/compiler/build environment, sampling settings, machine
labels or reference versions reject comparison by default. After reviewing those
differences, `--allow-context-change` enables an explicitly exploratory comparison;
it never bypasses corpus/protocol checks. Missing host metadata or matching machine
labels cannot prove the same physical machine was used. cjson5 versions, commits
and extension/runner hashes can change normally during development and are retained.

An optional gate is available outside ordinary unit tests:

```sh
.venv/bin/python benchmarks/libraries.py --compare /tmp/cjson5-benchmark/before/results.json /tmp/cjson5-benchmark/after/results.json --max-regression-percent 10
```

Exit codes are 1 for a cjson5 median exceeding the chosen slowdown percentage,
0 for success, and 2 for invalid inputs/execution failures. Reference slowdowns do
not gate cjson5. Inspect sample spread and rerun surprises; this is not a statistical
confidence test. Do not apply speed gates to smoke runs or shared CI runners.

## Corpus and measurement protocol

Corpus 1 includes tiny config, integer/float arrays, arrays of small arrays, wide
objects, Unicode strings, nested records, a long escaped/Unicode string and depth
100. Count controls entries; records use count/10 (10,000 at default), long strings
repeat a fragment count times, and depth is capped at 100. Floats use exact multiples
of 0.125, not comprehensive floating-point conversion cases. Two JSON5 workloads
add comments, bare keys, single quotes, trailing commas, plus signs and hex integers;
they measure decoding only for cjson5 and pyjson5.

Protocol 1 uses sequential fresh processes and fixed shuffled order per round.
Imports, corpus construction, validation and size traversal are outside timing.
One discarded warmup calibrates batches; if below 100 microseconds, 20 additional
calibration calls are discarded. Batches target 50 ms by default, at least one and
at most 200,000 calls. GC stays enabled. Destruction is timed; results are validated
before and after each timed batch.

Operations distinguish text/UTF-8 input, default encoding, compact text output and
compact bytes output. UTF-8 conversion is included to match return types. Unicode
is requested when supported. PyJSON5 always emits ASCII/HTML escapes; its native
decode/decode_utf8 (maxdepth=512) and encode/encode_bytes APIs are used. Default
output can differ in whitespace, escaping and return type. Every result must decode
to reference values; hashes/sizes expose representation differences. msgspec uses
generic Python values without a typed schema.

Memory uses independent single-call processes without warmup or timing batches.
High-water RSS is captured before validation and includes imports, construction,
retained source/reference graphs, temporary storage and results. Added peak subtracts
post-construction high water; zero does not mean zero allocation. These are process
footprints, not exact allocations or worst-case bounds.

**Retained size** estimates how much space the returned Python objects occupy.
After recording peak RSS, the runner adds up `sys.getsizeof()` for the result,
including lists, dictionaries, keys and values. It counts each object once,
even if many records share a string. For encoding, it measures the returned
text or bytes. Shared objects such as `None` and small integers count once
even if they already existed. The estimate excludes temporary parser storage
and allocator overhead outside the objects. It cannot predict how much RSS
will fall when you discard the result.

The JSON records each sample as `retained_bytes` and the median as
`median_retained_bytes`. The CSV’s `retained_bytes` column holds the median.
This extra measurement has its own version (`retained_size_version = 1`).
Timing, RSS and the default input set are unchanged.

Increment corpus/protocol versions when changing their semantics; never rewrite old
reports to make comparison pass. [Harness tests](../tests/test_benchmarks.py) freeze
source hashes and check comparison failures without optional packages or speed gates.

## Tested versions and history

| Measured UTC | cjson5 | CPython | Reference versions | Evidence |
| --- | --- | --- | --- | --- |
| 2026-12-16 | 0.1.0rc2, `3c86a04a086411ed5ebc18f08781f9bb89a3180c` | 3.12.8 | meteorjson 3.13.0; orjson 3.13.0; ujson 6.1.0; python-rapidjson 1.26; msgspec 0.23.0; pyjson5 2.0.1 | [Baseline report](../benchmarks/results/library-baseline-2026-12-16/results.json) |
| 2026-12-16 | 0.1.0rc2, `4e865640ca4a90db4b9a4f977829c5714ebbe7e9` plus local changes | 3.12.8 | stdlib json 3.12.8 and meteorjson 3.13.0 | [Encoder before](../benchmarks/results/encoder-builtins-2026-12-16-before.json) and [after](../benchmarks/results/encoder-builtins-2026-12-16-after.json) |
| 2026-12-16 | 0.1.0rc2, `4e865640ca4a90db4b9a4f977829c5714ebbe7e9` plus local changes | 3.12.8 | stdlib json 3.12.8, meteorjson 3.13.0 and pyjson5 2.0.1 | [Decoder before](../benchmarks/results/decoder-conversion-2026-12-16-before.json) and [after](../benchmarks/results/decoder-conversion-2026-12-16-after.json) |
| 2026-12-16 | 0.1.0rc2, `4e865640ca4a90db4b9a4f977829c5714ebbe7e9` plus local changes | 3.12.8 | stdlib json 3.12.8, meteorjson 3.13.0 and pyjson5 2.0.1 | [Parser before](../benchmarks/results/parser-arena-2026-12-16-before.json) and [after](../benchmarks/results/parser-arena-2026-12-16-after.json) |
| 2026-12-16–17 | Published 0.1.0rc2 and 0.1.0rc3 wheels | 3.12.8 | Same seven references and versions as the initial baseline | [rc2](../benchmarks/results/published-rc2-2026-12-17.json) and [rc3](../benchmarks/results/published-rc3-2026-12-17.json) |
| 2026-12-17 | Published rc3 wheel, unchanged local rc3 build and encoder candidate | 3.12.8 | stdlib json 3.12.8, meteorjson 3.13.0 and pyjson5 2.0.1 | [Wheel](../benchmarks/results/encoder-next-2026-12-17-rc3.json), [before](../benchmarks/results/encoder-next-2026-12-17-before.json), [after](../benchmarks/results/encoder-next-2026-12-17-after.json) |
| 2026-12-17 | Published rc3 wheel and local encoder candidate, all references | 3.12.8 | All seven pinned references | [Baseline](../benchmarks/results/encoder-libraries-2026-12-17-rc3.json) and [candidate](../benchmarks/results/encoder-libraries-2026-12-17-candidate.json) |
| 2026-12-18 | Compact encoder snapshots | 3.12.8 | Fresh rc3 and local controls, separate eight-library run | [Results and reports](#compact-encoder-snapshots) |
| 2026-12-18 | Native float conversion | 3.12.8 | Local controls and all seven references | [Results and reports](#native-float-conversion) |
| 2026-12-18 | Encoder memory use | 3.12.8 | Local builds and all seven references | [Results and reports](#encoder-memory-use) |
| 2026-12-18 | Decoder speed and memory | 3.12.8 | Published rc3, local builds and all seven references | [Results and reports](#decoder-speed-and-memory) |
| 2026-12-18 | Decoder memory use | 3.12.8 | Local builds and all seven references | [Results and reports](#decoder-memory-use) |
| 2026-12-18 | Retained result size | 3.12.8 | Published rc3, local builds and all seven references | [Results and reports](#memory-kept-by-the-result) |
| 2026-12-18 | Published 0.1.0rc3 and 0.1.0rc4 wheels | 3.12.8 | All seven pinned references | [Published-wheel comparison](#published-rc3-versus-rc4), including retained size and one-element lists |
| 2026-12-18 | Stable 0.1.1, isolated preparation at `bfde40f` | 3.12.8 | All seven pinned references | [Pre-release results and report](#stable-011-development-build) |
| 2026-12-18 | Stable 0.1.0, rebuilt preparation branch at `9c6c588` | 3.12.8 | All seven pinned references | [Pre-release results and report](#stable-010-development-build) |
| 2026-12-18 | Upcoming 0.1.0rc5, rebuilt candidate branch at `e21735f` | 3.12.8 | All seven pinned references | [Pre-release results and report](#upcoming-rc5-development-build) |
| 2026-12-18 | Stable 0.1.2, initial preparation at `f154623` | 3.15.3 | All seven pinned references | [Initial preparation](#initial-012-preparation-build) |
| 2026-12-18 | Stable 0.1.2, Unicode/call overhead at `ca327d9` | 3.15.3 | All seven pinned references | [Current results and report](#stable-012-development-build) |
| 2026-12-19 | 0.1.2 at `8e2c7df`, plus local decoder changes | 3.15.3 | cjson5-only before/after; no reference-library rerun | [Large object input copying](performance.md#large-object-input-copying), including one-million-key objects |
| 2026-12-19 | Initial input-copying snapshot at `be33740` (measured as 0.1.2) | 3.15.3 | All seven pinned references; README nested records only | [Historical README comparison](#initial-input-copying-measurements-with-012-metadata) |
| 2026-12-19 | 0.1.3 candidate at `0ce22f8`, planned tag `v0.1.3` | 3.15.3 | All seven pinned references; full 368-row suite | [Current 0.1.3 results](#013-candidate) |
| 2026-12-20 | 0.1.4 at `15ff5c0`, tag `v0.1.4` | 3.15.3 | All seven pinned references; full 368-row suite | [Historical 0.1.4 results](#014-candidate) |
| 2026-12-21 | 0.1.5 preparation at `c63df55`, released as tag `v0.1.5` | 3.15.3 | All seven pinned references; full 368-row suite | [Historical 0.1.5 results](#015-candidate) |
| 2026-12-21 | 0.1.6 candidate working diff on `7ac862b`, planned tag `v0.1.6` | 3.15.3 | All seven pinned references; full 368-row suite and mixed-graph cases | [Historical 0.1.6 results](#016-candidate) |
| 2026-12-22 | 0.1.7 candidate working diff on `0e3804d`, planned tag `v0.1.7`, unpublished | 3.15.3 | All seven pinned references; full 368-row suite and baseline encoder profiling | [Historical 0.1.7 results](#017-candidate) |
| 2026-12-22 | 0.1.8 candidate working diff on `8a437a0`, planned tag `v0.1.8`, unpublished | 3.15.3 | All seven pinned references; full 368-row suite and Unicode phase/API profiles, refreshed after the MSVC fix | [Historical 0.1.8 results](#018-candidate) |
| 2026-12-22 | 0.1.9 candidate working diff on `5bd6a20`, planned tag `v0.1.9`, unpublished | 3.15.3 | All seven pinned references; full 368-row suite, 90 focused API variants and decoder phase/profiles | [Historical 0.1.9 results](#019-candidate) |
| 2026-12-23 | 0.1.10 candidate working diff on `4fc2e70`, planned tag `v0.1.10`, unpublished | 3.15.3 | All seven pinned references; full 368-row suite and matched valid-input policy-cost checks | [Current 0.1.10 results](#0110-candidate) |

Retain reviewed representative reports in dated directories under `benchmarks/results/`;
keep scratch output elsewhere. Add a history row with actual versions/report links
when accepting a baseline. A package version may span many development commits;
retain commit and dirty state too. When upgrading reference pins, measure them,
retain a report, update the version evidence in `tests/test_benchmarks.py` to that
report and add a history row. Historical versions stay in their original reports.
Pins do not establish support on every Python/platform combination.

The initial report predates the maintained runner. Its unmodified
[original harness](../benchmarks/results/library-baseline-2026-12-16/harness.py),
[sanitized build summary](../benchmarks/results/library-baseline-2026-12-16/build.txt) and
[profiles](../benchmarks/results/library-baseline-2026-12-16/profiles.json) are archived
with it. The old harness is provenance, not the supported entry point. The maintained
runner preserves corpus/protocol 1 and accepts the original schema-1 report (implicit
protocol 1, three memory probes). That report lacks a machine label and its sandboxed
CPU/RAM queries returned null; Apple M1 Max and 64 GiB were read separately using
sysctl. Review missing fields when comparing later runs. The original measured
commit is historical evidence, not a measurement of the current checkout.

## Initial observations

Apple M1 Max, 64 GiB RAM, macOS 27.2.1 arm64, CPython 3.12.8, Apple clang 21.0.0;
the 10,000-record input was 1,266,401 UTF-8 bytes. Five timing samples and three
independent memory probes per row yielded:

| Library | Decode bytes, median ms | Encode bytes, median ms | Decode peak RSS, MiB | Encode peak RSS, MiB |
| --- | ---: | ---: | ---: | ---: |
| cjson5 | 66.62 | 212.39 | 91.3 | 96.7 |
| meteorjson | 6.67 | 2.05 | 47.1 | 36.8 |
| stdlib json | 12.41 | 10.86 | 43.9 | 37.9 |
| orjson | 5.99 | 1.33 | 47.5 | 36.6 |
| ujson | 8.94 | 6.38 | 47.0 | 38.1 |
| python-rapidjson | 12.00 | 5.92 | 45.8 | 38.1 |
| msgspec | 6.59 | 1.67 | 43.7 | 36.9 |
| pyjson5 | 13.60 | 11.32 | 47.3 | 37.0 |

cjson5/MeteorJSON latency was about 10 times for decoding and 104 times for encoding
this graph. One long string had smaller ratios: about 3.3 and 2.2 times. On JSON5
records, cjson5 decoded in 71.05 ms versus pyjson5's 13.71 ms. Profiles point to
Python graph snapshotting and per-value policies as optimization candidates.
Instrumented profile times cannot replace latency; cProfile cannot attribute C++
internals independently.

Capability probes are not a conformance audit. They show cjson5 preserving
`2**80 + 1` as an integer while MeteorJSON/orjson decode a rounded float; nonfinite
encoding also differs. Timed inputs use mutually supported finite values.

Initial local verification passed 95 root-discovery tests, three native checks,
archive checks and fresh wheel/source installs. That count is historical. Disk/network
I/O, cold imports, concurrency, async latency, rejection throughput and real application
inputs were not measured. Five samples expose spread, not formal confidence intervals
or general speed/memory guarantees.

## Direct snapshot experiment

The [synchronous encoder](../architecture.md#design-direction) can copy ordinary
built-in values straight into native storage. This removes the intermediate
Python node tuples, lists and generator steps. Both runs used the same local
benchmark tooling on the M1 Max above. The before run used the original encoder
at `4e86564`. The after run included the local changes to `_encoder.py` and
`src/native/python.cpp`. The reports retain hashes of the original build logs
and extensions, plus Git status. Both use the default count, five timing rounds and three
RSS probes. The full eight-library run above has a different selection.

To reproduce, use the before/after procedure above with these selections on
both builds, changing the label, build log and output directory for each run.

```sh
.venv/bin/python benchmarks/libraries.py --libraries cjson5 json meteorjson --operation dumps_default --operation dumps_bytes --machine-id m1-max-64g --label before --build-log /tmp/cjson5-benchmark/build-before.txt --output /tmp/cjson5-benchmark/before
.venv/bin/python benchmarks/libraries.py --compare benchmarks/results/encoder-builtins-2026-12-16-before.json benchmarks/results/encoder-builtins-2026-12-16-after.json
```

| Compact UTF-8 output | Before, median ms | After, median ms | Before / after peak RSS, MiB |
| --- | ---: | ---: | ---: |
| Tiny config | 0.0113 | 0.0054 | 30.7 / 30.5 |
| 100,000 integers | 153.91 | 28.85 | 84.5 / 54.5 |
| 100,000 floats | 170.48 | 45.17 | 90.8 / 59.5 |
| 100,000 small arrays | 638.14 | 57.34 | 219.3 / 139.6 |
| 100,000 object members | 196.70 | 38.74 | 119.1 / 87.1 |
| 100,000 Unicode strings | 124.22 | 15.64 | 110.3 / 84.7 |
| 10,000 nested records | 215.35 | 26.33 | 98.1 / 75.3 |
| One long string | 8.16 | 8.22 | 60.2 / 61.1 |
| Depth 100 | 0.1310 | 0.0167 | 30.7 / 30.7 |

Record latency fell 87.8% for compact bytes and 87.5% for default text.
For comparison, the after run took 10.98 ms with stdlib json and 2.06 ms
with MeteorJSON for compact record bytes. Long-string sample ranges overlap,
so its 0.8% increase is inconclusive. Output hashes matched for all nine cases
in both modes. These timings cover synchronous built-in graphs. Async encoding
still uses cooperative traversal. A late unsupported value can require a second
walk on the general path, and the direct copy holds the GIL continuously until
rendering. These measurements do not quantify fallback or thread latency.

## Synchronous decoder conversion

Both builds included the local encoder changes. The second build also converted
ordinary objects, floats and short integers directly in the binding, released the
UTF-32 input copy after parsing and compared token literals without constructing
temporary strings. The measurements cover these changes together. Both runs used
the same M1 Max, default count, five timing rounds and three RSS probes per row.
The harness, input hashes, library versions and semantic probe results matched.

Use the before/after procedure above with the following selection on each build.
Change the label, build log and output directory for the second run.

```sh
.venv/bin/python benchmarks/libraries.py --libraries cjson5 json meteorjson pyjson5 --operation loads_str --operation loads_bytes --machine-id m1-max-64g --label before --build-log /tmp/cjson5-benchmark/build-before.txt --output /tmp/cjson5-benchmark/before
.venv/bin/python benchmarks/libraries.py --compare benchmarks/results/decoder-conversion-2026-12-16-before.json benchmarks/results/decoder-conversion-2026-12-16-after.json
```

| cjson5 workload | Text median ms, before / after | UTF-8 median ms, before / after | UTF-8 peak RSS MiB, before / after |
| --- | ---: | ---: | ---: |
| Tiny config | 0.0052 / 0.0041 | 0.0059 / 0.0049 | 31.0 / 31.0 |
| 100,000 integers | 56.95 / 13.84 | 56.79 / 13.98 | 70.6 / 70.7 |
| 100,000 floats | 37.26 / 16.65 | 37.32 / 16.73 | 73.3 / 73.2 |
| 100,000 small arrays | 99.40 / 46.78 | 98.56 / 46.75 | 177.5 / 174.4 |
| 100,000 object members | 96.09 / 30.82 | 96.49 / 31.11 | 117.6 / 102.0 |
| 100,000 Unicode strings | 20.26 / 20.12 | 22.10 / 22.22 | 107.6 / 107.1 |
| 10,000 nested records | 67.62 / 29.30 | 67.09 / 29.66 | 91.7 / 91.2 |
| One long string | 6.04 / 5.97 | 7.30 / 7.25 | 62.2 / 58.9 |
| Depth 100 | 0.0124 / 0.0124 | 0.0131 / 0.0131 | 30.7 / 31.0 |
| JSON5 config | 0.0053 / 0.0043 | 0.0060 / 0.0051 | 30.9 / 31.0 |
| 10,000 JSON5 records | 70.85 / 33.46 | 70.81 / 33.33 | 91.8 / 92.2 |

Nested record latency fell 56.7% for text and 55.8% for bytes. For the same
record bytes the second run measured 12.51 ms for stdlib json, 6.72 ms for
MeteorJSON and 13.41 ms for pyjson5. JSON5 record byte latency fell 52.9%,
with pyjson5 at 14.20 ms. The string and depth cases had overlapping timing
ranges. Peak RSS fell most for wide objects and changed little for records.
These runs measure default synchronous decoding. They do not measure hooks,
duplicate rejection, explicit digit caps, async conversion or GIL contention.

## Native parser storage

Both builds included the earlier encoder and decoder conversion changes. A
fresh baseline and candidate ran on the same M1 Max with the [decoder
selection above](#synchronous-decoder-conversion), five timing rounds and
three independent RSS probes per row. The 80 rows matched on input hashes,
versions and semantic probes. The candidate stores nodes in completion order,
decodes escapes in its owned source buffer and widens the synchronous input
in one pass. The timings cover all of these changes together.

```sh
.venv/bin/python benchmarks/libraries.py --compare benchmarks/results/parser-arena-2026-12-16-before.json benchmarks/results/parser-arena-2026-12-16-after.json
```

| cjson5 workload | Text median ms, before / after | UTF-8 median ms, before / after | UTF-8 peak RSS MiB, before / after |
| --- | ---: | ---: | ---: |
| Tiny config | 0.0041 / 0.0036 | 0.0048 / 0.0044 | 30.9 / 31.0 |
| 100,000 integers | 13.86 / 8.33 | 14.08 / 8.31 | 71.5 / 52.7 |
| 100,000 floats | 16.52 / 10.28 | 16.74 / 10.30 | 73.6 / 54.2 |
| 100,000 small arrays | 45.49 / 24.70 | 45.40 / 24.60 | 174.7 / 106.4 |
| 100,000 object members | 30.80 / 20.32 | 31.14 / 20.37 | 101.5 / 79.2 |
| 100,000 Unicode strings | 19.79 / 8.46 | 21.79 / 9.87 | 106.2 / 83.7 |
| 10,000 nested records | 28.97 / 15.30 | 29.12 / 15.38 | 91.7 / 66.0 |
| One long string | 5.96 / 2.22 | 7.36 / 3.54 | 58.6 / 54.2 |
| Depth 100 | 0.0124 / 0.0082 | 0.0131 / 0.0091 | 31.1 / 30.5 |
| JSON5 config | 0.0043 / 0.0037 | 0.0050 / 0.0045 | 31.0 / 31.0 |
| 10,000 JSON5 records | 32.72 / 19.21 | 33.09 / 19.10 | 92.8 / 66.1 |

For nested record bytes, median latency fell 47.2% and median process peak
RSS fell 28.1%. The second run measured 12.40 ms for stdlib json, 6.67 ms for
MeteorJSON and 13.35 ms for pyjson5. JSON5 record bytes took 19.10 ms for
cjson5 and 13.84 ms for pyjson5. Tiny inputs and depth 100 stayed near the
process memory baseline. These measurements cover default synchronous calls.

The [native storage tool](performance.md#memory-and-async-phases) ran at count
100,000 with Apple clang 21.0.0 and CMake Release (`-O3 -DNDEBUG -std=c++14`).
The [before](../benchmarks/results/parser-storage-2026-12-16-before.jsonl) and
[after](../benchmarks/results/parser-storage-2026-12-16-after.jsonl) reports
show 112 versus 40 bytes per node. The estimated arena for 100,000 object
members fell from 28.77 MB to 5.24 MB, excluding the same 10.49 MB source
capacity in both reports. The old estimate included some inline string storage
twice. Use the RSS results above for whole-process memory. The new decoder
retains its UTF-32 buffer through conversion, so comment-heavy input can keep
substantial memory live even with very few nodes.


## Published rc2 versus rc3

[Published rc2 report](../benchmarks/results/published-rc2-2026-12-17.json)
and [published rc3 report](../benchmarks/results/published-rc3-2026-12-17.json)
measure the actual PyPI wheels on the same Apple M1 Max, 64 GiB RAM,
macOS 27.2.1 arm64 and CPython 3.12.8. The rc2 run started on December 16
and the rc3 run finished on December 17, 2026 UTC. Each wheel was installed
in a fresh environment from PyPI with binary-only selection. Wheel filenames
and SHA-256 hashes from pip's installation reports matched PyPI's file records.

| Package | Wheel | SHA-256 |
| --- | --- | --- |
| 0.1.0rc2 | `cjson5-0.1.0rc2-cp312-cp312-macosx_11_0_arm64.whl` | `d9788064829ffd78125ccaf4936cf21b7199fc3116b5a17c88a203da25d1ff66` |
| 0.1.0rc3 | `cjson5-0.1.0rc3-cp312-cp312-macosx_11_0_arm64.whl` | `0a3a3e0758cffd166309d3e9ee2059d614fbb4154727d4a110fc049214c2898a` |

All eight libraries ran the full corpus/protocol 1 with count 100,000,
five timing rounds, 50 ms target batches and three independent RSS probes
per row. The 368 rows per version cover nine JSON workloads in five
operations, plus two JSON5 workloads for cjson5 and pyjson5 in two input modes.
Reference versions were unchanged from the pinned baseline. Runs were sequential,
with no builds, tests or profiling alongside timing.

The report Git commit identifies the runner checkout at `760c36c` plus the
installed-mode tooling changes. It does not identify the measured package source.
The original wheels and extension hashes identify the installed packages.
Package imports and native extensions came from their respective environments.
Only report metadata was redacted for sharing. All 736 measurement rows retain
their original values.

### Decoding published wheels

Median latency and median process peak RSS for UTF-8 bytes follow. Speedup
is rc2 latency divided by rc3 latency.

| Workload | Median ms, rc2 / rc3 | Speedup | Peak RSS MiB, rc2 / rc3 |
| --- | ---: | ---: | ---: |
| Tiny config | 0.0058 / 0.0043 | 1.35× | 30.7 / 30.9 |
| 100,000 integers | 56.40 / 8.52 | 6.62× | 70.7 / 52.3 |
| 100,000 floats | 37.82 / 10.59 | 3.57× | 73.7 / 53.8 |
| 100,000 small arrays | 97.67 / 26.37 | 3.70× | 174.0 / 104.3 |
| 100,000 object members | 95.86 / 20.64 | 4.64× | 120.7 / 78.9 |
| 100,000 Unicode strings | 22.42 / 11.18 | 2.01× | 106.3 / 83.7 |
| 10,000 nested records | 66.41 / 16.10 | 4.12× | 91.4 / 66.3 |
| One long string | 7.34 / 3.60 | 2.04× | 62.3 / 53.8 |
| Depth 100 | 0.0129 / 0.0095 | 1.35× | 30.8 / 30.8 |
| JSON5 config | 0.0060 / 0.0044 | 1.36× | 30.9 / 31.1 |
| 10,000 JSON5 records | 69.62 / 19.99 | 3.48× | 91.8 / 66.3 |

### Encoding published wheels

Compact UTF-8 output includes UTF-8 conversion in both measurements.

| Workload | Median ms, rc2 / rc3 | Speedup | Peak RSS MiB, rc2 / rc3 |
| --- | ---: | ---: | ---: |
| Tiny config | 0.0113 / 0.0052 | 2.20× | 30.9 / 31.0 |
| 100,000 integers | 153.75 / 20.58 | 7.47× | 84.7 / 51.2 |
| 100,000 floats | 171.17 / 36.23 | 4.72× | 90.7 / 56.2 |
| 100,000 small arrays | 632.65 / 44.48 | 14.22× | 219.4 / 113.9 |
| 100,000 object members | 196.78 / 31.00 | 6.35× | 117.2 / 82.5 |
| 100,000 Unicode strings | 123.66 / 15.00 | 8.24× | 110.9 / 81.4 |
| 10,000 nested records | 212.13 / 22.76 | 9.32× | 97.6 / 66.5 |
| One long string | 8.18 / 8.02 | 1.02× | 60.6 / 60.4 |
| Depth 100 | 0.1309 / 0.0155 | 8.44× | 30.9 / 31.1 |

For nested record bytes, decoding latency fell 75.8% and process peak RSS
fell 27.4%. Encoding latency fell 89.3% and process peak RSS fell 31.9%.
All 49 cjson5 workload/operation rows had lower medians in rc3.
Long-string encoding improved only 1–2%. Default and compact-text sample ranges
overlapped. Byte-output ranges were separate in this run.
Tiny and deep workloads remained near the process memory baseline.

For the same 10,000 nested records, the rc3 run measured the following
reference performance. Output details and capability differences are described
in the protocol and retained semantic probes.

| Library | Decode UTF-8 median ms | Encode compact UTF-8 median ms |
| --- | ---: | ---: |
| cjson5 | 16.10 | 22.76 |
| meteorjson | 6.60 | 2.06 |
| json | 12.42 | 10.81 |
| orjson | 6.13 | 1.33 |
| ujson | 8.81 | 6.30 |
| rapidjson | 12.09 | 5.73 |
| msgspec | 6.52 | 1.66 |
| pyjson5 | 13.33 | 11.50 |

All semantic probes matched across the two runs. Source hashes, transport
types and encoded output hashes/sizes matched in every corresponding row.
The geometric mean latency change for each reference library was between
−0.1% and +0.5% across its rows, providing a check on host drift. That does
not establish confidence intervals or eliminate sequential-run bias.

Use the installed-wheel procedure above, then compare the retained reports:

```sh
.venv/bin/python benchmarks/libraries.py --compare benchmarks/results/published-rc2-2026-12-17.json benchmarks/results/published-rc3-2026-12-17.json
```

Both distributions passed installed metadata and their own release's semantic
suite before timing. The rc3 tests include a private native encoder entry point
that rc2 does not expose, so the rc2 checks use the rc2 tag's tests.
The benchmark independently checks result equivalence outside every timed batch.

These are synchronous default-policy workloads on one host and Python version.
Async performance, custom hooks, explicit limits, concurrent calls, rejection
throughput, cold imports and other platforms were not measured. Whole-process
RSS includes the interpreter, reference graph and input as well as library
allocations. The two releases include their respective published build settings,
so this comparison measures the packages users install.


## 0.1.5 candidate

**Released as tag `v0.1.5`.** The historical README comparison
uses the [fresh 0.1.5 report](../benchmarks/results/v0.1.5-2026-12-21.json),
measured from clean source commit `c63df5509ecf3285992d9261c64e29cb01b3bec6`
after a forced rebuild. [Actual build commands](../benchmarks/results/v0.1.5-2026-12-21-build.txt)
retain compiler flags with local paths redacted. Library/version/build/reference/
harness input hashes were captured while measurement was in progress, checked
against the clean measured commit, and checked unchanged afterward; the reviewed
report retains that snapshot as `source_hashes`. Later README/checker changes
do not alter those measured inputs.

All 368 rows use count 100,000, five timing samples, 50 ms target batches and
three independent memory probes on macOS 27.2.1 arm64, GIL-enabled CPython
3.15.3 and AppleClang 21, runner `m1-max-64g`. The run took place on
2026-12-21, 17:27–17:34 UTC. Build, tests and profiling did not overlap
measurement. References remain stdlib json 3.15.3, MeteorJSON/orjson 3.13.0,
ujson 6.1.0, python-rapidjson 1.26, msgspec 0.23.0 and pyjson5 2.0.1.
All 368 source/output fingerprints match the historical 0.1.4 suite.
Raw logs/reports remain outside the repository; reviewed copies redact local
metadata without changing versions, samples or measured build digests.

The full suite contains ordinary data; it does not exercise the native datetime/
UUID improvements. Those are measured separately in the
[native-type experiment](#015-native-type-encoding). UTF-8 decode uses bytes;
compact encode retains the unchanged text-to-UTF-8 adapter. This is a fresh
candidate baseline, not evidence of an additional plain-data speedup or HTTP
throughput. No cross-platform performance or publication is claimed.

cjson5 medians: latency in milliseconds, process peak and retained result in MiB.

| Workload | Decode ms | Decode peak | Retained | Encode ms | Encode peak |
| --- | ---: | ---: | ---: | ---: | ---: |
| Tiny config | 0.0010 | 33.5 | 0.0005 | 0.0015 | 33.7 |
| 100,000 integers | 3.99 | 42.7 | 3.4333 | 2.58 | 40.1 |
| 100,000 floats | 4.92 | 43.2 | 3.0518 | 2.69 | 41.4 |
| 100,000 small arrays | 17.62 | 65.8 | 11.0627 | 8.98 | 56.2 |
| 100,000 object members | 15.85 | 66.7 | 10.9994 | 5.83 | 57.0 |
| 100,000 Unicode strings | 9.00 | 79.6 | 11.0203 | 8.84 | 71.0 |
| 10,000 nested records | 10.10 | 51.2 | 7.0341 | 5.99 | 47.3 |
| One long string | 3.36 | 56.5 | 3.4335 | 6.34 | 54.7 |
| Depth 100 | 0.0066 | 33.6 | 0.0061 | 0.0091 | 33.6 |
| JSON5 config | 0.0010 | 33.6 | 0.0005 | — | — |
| 10,000 JSON5 records | 11.35 | 51.1 | 7.0341 | — | — |

The README comparison is now generated by `tools/update_readme.py`, with its
selected report recorded inside the generated block. `--check` rejects a
version mismatch, changed measured inputs, incomplete reports and edited table
values. It runs in both local verification and maintenance CI; benchmark
references and timed measurements are not needed for the check. Ten focused
regressions cover stale-version/source/table failures, CRLF checkouts and regeneration. Earlier
full-suite comparisons remain historical below.

The final shared verifier passed all 203 root-discovered tests on macOS arm64 /
CPython 3.15.3, native checks, benchmark smoke, archive validation, strict metadata
checks and fresh wheel/source installations. All ten README regressions also
passed on CPython 3.12.8. The retained wheel description and sdist README/PKG-INFO
match the updated README exactly after line-ending normalization. Actionlint
1.7.12 passed; Lychee 0.24.2's offline Markdown/fragment check reported zero
errors. `git diff --check` and the README consistency check passed. These are
local results; the tagged matrix and both index installation suites subsequently
passed, as recorded in [release evidence](releasing.md#published-stable-release--015). Native sanitizer
evidence for the unchanged implementation is recorded in the
[native-type experiment](#015-native-type-encoding).

## 0.1.4 candidate

**Released as tag `v0.1.4`; historical.** The 0.1.4 README used the
[full 0.1.4 report](../benchmarks/results/v0.1.4-2026-12-20.json), measured
from clean source commit `15ff5c02f97b853f0835bc084ac6de8c4dbfd56f` after a
forced native rebuild. [Actual build commands](../benchmarks/results/v0.1.4-2026-12-20-build.txt)
are retained with local paths redacted. Later test-synchronization and release
documentation changes do not alter the library, build inputs or benchmark
harness. Tagged build and publication have separate [release evidence](releasing.md#published-stable-release--014).

All 368 rows use count 100,000, five timing samples, 50 ms target batches and
three independent memory probes on macOS 27.2.1 arm64, GIL-enabled CPython
3.15.3 and AppleClang 21. The runner is an Apple M1 Max with 64 GiB RAM,
checked separately using `sysctl`; automatic sandboxed CPU/RAM probes remain
null in the raw report. Reference versions are stdlib json 3.15.3,
MeteorJSON/orjson 3.13.0, ujson 6.1.0, python-rapidjson 1.26, msgspec 0.23.0
and pyjson5 2.0.1. Builds, tests and profiling did not overlap measurement.
All 368 workload/output fingerprints match the preceding 0.1.3 suite; the
comparison context differs only by the explicit runner label. Historical
reports retain their actual versions and measured sources.

Default decode from UTF-8 bytes; compact encode retains the existing
text-to-UTF-8 adapter, including for cjson5. Direct `dumps_bytes` and native
options are measured in the separate [response workload](#014-response-encoding).
Latency is milliseconds; process peak and retained result memory are MiB.

| Workload | Decode ms | Decode peak | Retained | Encode ms | Encode peak |
| --- | ---: | ---: | ---: | ---: | ---: |
| Tiny config | 0.0010 | 33.6 | 0.0005 | 0.0015 | 33.6 |
| 100,000 integers | 4.02 | 42.7 | 3.4333 | 2.56 | 40.0 |
| 100,000 floats | 4.87 | 43.4 | 3.0518 | 2.68 | 41.6 |
| 100,000 small arrays | 17.14 | 65.7 | 11.0627 | 8.99 | 57.6 |
| 100,000 object members | 15.19 | 66.7 | 10.9994 | 5.83 | 56.5 |
| 100,000 Unicode strings | 9.21 | 77.9 | 11.0203 | 8.66 | 70.5 |
| 10,000 nested records | 10.12 | 51.2 | 7.0341 | 5.93 | 48.8 |
| One long string | 3.36 | 56.7 | 3.4335 | 6.25 | 54.7 |
| Depth 100 | 0.0067 | 33.7 | 0.0061 | 0.0090 | 33.5 |
| JSON5 config | 0.0010 | 33.6 | 0.0005 | — | — |
| 10,000 JSON5 records | 11.36 | 50.9 | 7.0341 | — | — |

The standard nested-record and Unicode/escaped-field cases differ from the
long-ASCII response workload; their results do not establish the same speedup.
No universal latency/memory guarantee or HTTP/MeteorJSON parity is claimed.

## 0.1.3 candidate

The preceding README used the [0.1.3 report](../benchmarks/results/v0.1.3-2026-12-19.json),
measured after setting `project.version` to `0.1.3` and rebuilding source commit
`0ce22f8cc052ea76db4f1099b9fca83494f0ce8b`. Version 0.1.3 is now published from
tag `v0.1.3`; [release evidence](releasing.md#published-stable-release--013)
records the separate tagged build and index checks. [Actual benchmark build commands](../benchmarks/results/v0.1.3-2026-12-19-build.txt)
are retained with local paths redacted. Earlier reports retain their original
measured versions and are historical below.

All 368 rows use the unchanged eight-library protocol on macOS 27.2.1 arm64,
GIL-enabled CPython 3.15.3 and Apple Clang 21: count 100,000, five timing rounds,
50 ms target batches and three independent memory probes. Reference versions
are stdlib json 3.15.3, MeteorJSON/orjson 3.13.0, ujson 6.1.0,
python-rapidjson 1.26, msgspec 0.23.0 and pyjson5 2.0.1. Builds, tests and profiling
did not overlap timing. The cjson5 compact-bytes adapter still encodes returned
text as UTF-8, preserving comparison with earlier protocols.

Default decode from UTF-8 bytes; compact encode through that adapter.
Latency is milliseconds, peak/retained memory is MiB.

| Workload | Decode ms | Decode peak | Retained | Encode ms | Encode peak |
| --- | ---: | ---: | ---: | ---: | ---: |
| Tiny config | 0.0009 | 33.2 | 0.0005 | 0.0015 | 33.4 |
| 100,000 integers | 3.80 | 42.7 | 3.4333 | 2.47 | 39.7 |
| 100,000 floats | 4.71 | 43.3 | 3.0518 | 2.57 | 41.4 |
| 100,000 small arrays | 16.60 | 66.0 | 11.0627 | 8.63 | 56.3 |
| 100,000 object members | 14.13 | 66.6 | 10.9994 | 5.46 | 56.1 |
| 100,000 Unicode strings | 8.63 | 78.4 | 11.0203 | 8.30 | 70.6 |
| 10,000 nested records | 9.64 | 50.9 | 7.0341 | 5.63 | 47.3 |
| One long string | 3.19 | 56.5 | 3.4335 | 6.02 | 54.6 |
| Depth 100 | 0.0065 | 33.4 | 0.0061 | 0.0087 | 33.5 |
| JSON5 config | 0.0010 | 33.3 | 0.0005 | — | — |
| 10,000 JSON5 records | 10.77 | 50.9 | 7.0341 | — | — |

The [one-million-key 0.1.3 report](../benchmarks/results/v0.1.3-million-2026-12-19.json)
uses the same five timing rounds and three memory probes. The
[input-copying comparison](performance.md#large-object-input-copying) pairs it
with the original 0.1.2 baseline. Measurements are workload-specific observations,
not cross-platform or universal speed/memory guarantees. Repeat the full suite
with the [next-version procedure](#benchmark-the-upcoming-release).

## Initial input-copying measurements with 0.1.2 metadata

The earlier README used an [eight-library nested-record report](../benchmarks/results/decoder-input-readme-2026-12-19.json)
from clean commit `be3374004715dc63f647e40debf24078ce6d868a`, with
[actual build commands](../benchmarks/results/decoder-input-readme-2026-12-19-build.txt)
retained after path redaction. That report measured 0.1.2 metadata before the
0.1.3 version was selected. It does not measure the published 0.1.2 wheel or
replace the fresh 0.1.3 report above.

On macOS 27.2.1 arm64 / GIL-enabled CPython 3.15.3 / Apple Clang 21, all eight
libraries decoded UTF-8 JSON and encoded compact UTF-8 bytes for the same 10,000
nested records. All 16 rows come from this run, with five timing rounds, three
independent memory probes, count 100,000 and 50 ms target batches. The existing
protocol and text-to-UTF-8 adapter for cjson5 encoding are unchanged. No build,
test or profiling work overlapped timing.

Reference versions: stdlib json 3.15.3, MeteorJSON/orjson 3.13.0, ujson 6.1.0,
python-rapidjson 1.26, msgspec 0.23.0 and pyjson5 2.0.1. cjson5 decoded these
records in 10.07 ms, with 51.2 MiB median process peak and 7.03 MiB retained;
encoding took 5.83 ms with 47.2 MiB peak. The archived report carries every library's
results for that historical build. These observations do not establish a general
speed or memory guarantee.

This historical run covers nested records only. The current
[input-copying comparison](performance.md#large-object-input-copying) uses the
fresh 0.1.3 full suite and one-million-key report. New measurements follow the
[next-version procedure](#benchmark-the-upcoming-release).

## Stable 0.1.2 development build

The [Unicode/call-overhead report](../benchmarks/results/development-0.1.2-unicode-calls-2026-12-18.json)
measures clean source commit `ca327d977cdd6dc9d821440ede29c058f54b420f`. The 0.1.2
preparation README used this run; the current 0.1.3 comparison is above.
Earlier service and initial preparation results remain historical below.
Later report/documentation commits do not change the measured library or harness.

Host: Apple M1 Max, 64 GiB RAM, macOS 27.2.1 arm64, GIL-enabled CPython 3.15.3.
The unchanged pinned eight-library protocol completed 368 rows, each with five
timing samples and three independent memory probes, count 100,000 and 50 ms target
batches. Reference versions are json 3.15.3, MeteorJSON/orjson 3.13.0, ujson 6.1.0,
python-rapidjson 1.26, msgspec 0.23.0 and pyjson5 2.0.1. No timing overlapped builds,
tests or profiling. Reports retain native, package, harness and build-log hashes;
private paths and build-log contents are redacted. These are local checkout builds.
All 368 workload/output fingerprints match the preceding service follow-up.
The cross-library bytes adapter still converts cjson5 text to UTF-8; the matched
harness below measures direct `dumps_bytes` separately.

### Unicode and call-overhead comparison

The frozen [harness](../benchmarks/unicode_calls.py) measures public synthetic
payloads, 2,000 small records or one long mixed-Unicode string, plus tiny calls.
A fresh isolated control rebuild of the original PR head at `ea60648` supplies the
[before report](../benchmarks/results/unicode-calls-0.1.2-before.json); the
[after report](../benchmarks/results/unicode-calls-0.1.2-after.json) uses the
current source above. Both use the same CPython interpreter and harness hash,
five calibrated samples with alternating case order, and validate decoded values.
timeit disables cyclic GC in this matched harness; the full library protocol enables it.
The control ran immediately before the candidate. Backends were not interleaved;
small differences can include host drift. All cases are shown, including regressions.
Negative time change means less time per call.

| Operation | Before µs | After µs | Time change |
| --- | ---: | ---: | ---: |
| `latin1_unique_text` | 457.86 | 463.02 | +1.1% |
| `latin1_unique_utf8` | 485.19 | 491.38 | +1.3% |
| `latin1_unique_escaped` | 547.37 | 578.33 | +5.7% |
| `bmp_unique_text` | 442.03 | 418.51 | -5.3% |
| `bmp_unique_utf8` | 489.48 | 468.77 | -4.2% |
| `bmp_unique_escaped` | 601.77 | 603.32 | +0.3% |
| `astral_unique_text` | 459.27 | 457.06 | -0.5% |
| `astral_unique_utf8` | 485.51 | 479.60 | -1.2% |
| `astral_unique_escaped` | 564.79 | 542.87 | -3.9% |
| `astral_repeated_text` | 448.91 | 378.79 | -15.6% |
| `astral_repeated_utf8` | 473.80 | 405.33 | -14.5% |
| `astral_repeated_escaped` | 549.27 | 481.63 | -12.3% |
| `unicode_long_text` | 164.80 | 67.33 | -59.1% |
| `unicode_long_utf8` | 300.71 | 212.31 | -29.4% |
| `unicode_long_escaped` | 1017.81 | 975.65 | -4.1% |
| `tiny_loads_text` | 1.37 | 0.71 | -48.3% |
| `tiny_loads_utf8` | 1.81 | 0.73 | -59.8% |
| `tiny_dumps` | 0.92 | 0.67 | -27.5% |
| `tiny_dumps_bytes` | 0.91 | 0.66 | -27.6% |
| `tiny_configured` | 1.18 | 1.13 | -4.4% |

The shared grammar selects a JSON5 or strict-JSON template instance once per
parse, removing repeated mode checks from inner loops. Long unescaped wide
strings use vectorizable control-character scans. Compact
storage uses Latin-1, BMP or four-byte characters as required, and wider escapes
retry from unchanged input before conversion. Repeated Unicode values can share
a bounded per-call cache, which stops probing low-reuse workloads. Unique short
Unicode collections and escape-heavy documents remain a limit; this does not
establish a universal Unicode speedup or parity with MeteorJSON.

Default sync calls use smaller native vectorcall entries. Decode policies are
created lazily for warnings/constants/long integers; UTF encoding detection for
default binary input moves into the binding. Bounded tiny native scans/renders
avoid a GIL handoff. Large/general phases still release it, and async worker,
callback context and cancellation semantics are unchanged.

The [refreshed service harness report](../benchmarks/results/service-0.1.2-unicode-calls.json)
also identifies this source/build and validates native service response output.
The real hs-utils repository and HTTP harness remain private and unavailable.
These serialization measurements cannot establish HTTP throughput or p99 gains.

### Current decoder and encoder results

Default decode from UTF-8 bytes; compact encode using the unchanged text-to-bytes
adapter. Latency is milliseconds, peak/retained memory is MiB.

| Workload | Decode ms | Decode peak | Retained | Encode ms | Encode peak |
| --- | ---: | ---: | ---: | ---: | ---: |
| Tiny config | 0.00 | 33.5 | 0.0005 | 0.00 | 33.5 |
| 100,000 integers | 4.85 | 43.3 | 3.4333 | 2.55 | 39.9 |
| 100,000 floats | 6.00 | 43.5 | 3.0518 | 2.64 | 41.5 |
| 100,000 small arrays | 19.49 | 67.9 | 11.0627 | 9.09 | 56.3 |
| 100,000 object members | 17.52 | 67.3 | 10.9994 | 5.70 | 56.8 |
| 100,000 Unicode strings | 9.87 | 79.7 | 11.0203 | 8.59 | 71.9 |
| 10,000 nested records | 11.14 | 52.3 | 7.0341 | 5.82 | 47.5 |
| One long string | 3.62 | 56.8 | 3.4335 | 6.18 | 54.9 |
| Depth 100 | 0.01 | 33.7 | 0.0061 | 0.01 | 33.5 |
| JSON5 config | 0.00 | 33.5 | 0.0005 | — | — |
| 10,000 JSON5 records | 12.16 | 52.3 | 7.0341 | — | — |

## Earlier 0.1.2 service follow-up build

The earlier [service follow-up report](../benchmarks/results/development-0.1.2-service-gaps-2026-12-18.json)
measures clean source commit `61e25cccc8a9dc4c18cb65c83cd73326836bb154` after the remaining
service gaps were addressed. It supplied the README table before the Unicode/call-overhead follow-up; the earlier report remains historical below. Both use CPython
3.15.3 and the same pinned reference versions. Later commits add reports/docs,
without changing the measured library/build/harness inputs.

The full eight-library run completed 368 rows with five timing samples and three
independent memory probes per row, count 100,000 and 50 ms target batches.
Records contain 10,000 nested records. Host: Apple M1 Max, 64 GiB RAM, macOS
27.2.1 arm64, GIL-enabled CPython 3.15.3. References: stdlib json 3.15.3,
MeteorJSON/orjson 3.13.0, ujson 6.1.0, python-rapidjson 1.26, msgspec 0.23.0,
pyjson5 2.0.1. Timing did not overlap builds/tests/profiling. Reviewed reports
retain samples and actual source/native/harness/build-log hashes; private paths
and log contents are removed. This is a checkout build, not a portable wheel.
The existing cross-library bytes adapter still converts cjson5 text to UTF-8;
direct bytes output is measured in the service report.

### Follow-up service comparison

The frozen [harness](../benchmarks/service_gaps.py),
[before](../benchmarks/results/service-gaps-0.1.2-before.json) and
[after](../benchmarks/results/service-gaps-0.1.2-after.json) reports use the same
CPython 3.15.3 interpreter and public synthetic payloads. Five samples alternate
case order. The baseline uses the original PR source at `350a1c8`; the new report
records the clean source above. Both retain source/harness/native hashes. The
new `non_str_keys` case was unsupported before and is not a timing comparison.

| Operation | Before µs | After µs |
| --- | ---: | ---: |
| Small configured encode | 4.30 | 1.26 |
| Small configured encode, unused hook | 6.05 | 1.43 |
| Small response, native types/bytes | 7.30 | 3.40 |
| Dataclass page | 316.04 | 197.94 |
| Equivalent dict page, native types | 190.61 | 173.03 |
| Escaped ASCII decode | 295.96 | 269.85 |
| UTF-8 decode | 248.06 | 233.69 |

Dataclass field definitions are cached per metadata mapping for each call, while
values are read per instance. Descriptors/custom attribute access and tzinfo may
still execute Python. Normal sync field traversal uses the binding; async and
policy-heavy calls retain cooperative/general traversal. The common-options
path preserves option and coroutine-hook validation. ASCII escapes use narrow
storage until a wider escaped code point requests a native-only Unicode retry.
The UTF-8 case records the observed limit: no general Unicode speedup is claimed.
Calls still have overhead and no parity with MeteorJSON is promised.

The [fresh original service workload](../benchmarks/results/service-0.1.2-followup-python315.json)
also records this commit and native build. The real hs-utils repository/harness
is private and unavailable, as confirmed by the maintainer; no HTTP throughput
or p99 improvement is established. Earlier CPython 3.12 before/after results
remain separately labelled in [performance](performance.md#service-response-workloads).

### Decoder results

UTF-8 bytes, default options. Peak and retained memory are MiB.

| Workload | 0.1.2, ms | Peak, MiB | Retained, MiB |
| --- | ---: | ---: | ---: |
| Tiny config | 0.00 | 33.3 | 0.0005 |
| 100,000 integers | 4.72 | 43.2 | 3.4333 |
| 100,000 floats | 5.92 | 43.3 | 3.0518 |
| 100,000 small arrays | 20.32 | 67.5 | 11.0627 |
| 100,000 object members | 16.55 | 67.7 | 10.9994 |
| 100,000 Unicode strings | 9.90 | 77.9 | 11.0203 |
| 10,000 nested records | 11.04 | 52.1 | 7.0341 |
| One long string | 4.03 | 56.5 | 3.4335 |
| Depth 100 | 0.01 | 33.3 | 0.0061 |
| JSON5 config | 0.00 | 33.2 | 0.0005 |
| 10,000 JSON5 records | 12.14 | 52.1 | 7.0341 |

### Encoder results

Compact UTF-8 bytes using the unchanged text-to-UTF-8 adapter.

| Workload | 0.1.2, ms | Peak, MiB | Retained, MiB |
| --- | ---: | ---: | ---: |
| Tiny config | 0.00 | 33.3 | 0.0001 |
| 100,000 integers | 2.54 | 39.8 | 0.5616 |
| 100,000 floats | 2.63 | 41.6 | 0.8176 |
| 100,000 small arrays | 8.77 | 56.0 | 1.7061 |
| 100,000 object members | 5.53 | 56.2 | 1.6001 |
| 100,000 Unicode strings | 8.47 | 70.5 | 1.8968 |
| 10,000 nested records | 5.87 | 47.3 | 1.2078 |
| One long string | 6.20 | 54.7 | 1.6213 |
| Depth 100 | 0.01 | 33.4 | 0.0002 |

## Initial 0.1.2 preparation build

The [0.1.2 development report](../benchmarks/results/development-0.1.2-2026-12-18.json)
measures clean preparation commit `f154623c572fd3b912a11bcf3ef6d9549eb4e413` on
`codex/prepare-0.1.2`, before merging, tagging or publication. Later commits add
only reviewed documentation, reports and validation evidence. The forced build
log digest, native/package/harness hashes and actual pinned versions are retained.
This is a local checkout build, not a published wheel or a portable-wheel result.

The full eight-library suite completed **368 rows**, five fresh-process timing
samples and three independent memory probes per row. Count is 100,000, records
contain 10,000 nested records, target batches are 50 ms, and timing runs without
concurrent builds/tests/profiling. The host is Apple M1 Max, 64 GiB RAM,
macOS 27.2.1 arm64 and GIL-enabled CPython 3.15.3. References are stdlib json
3.15.3, MeteorJSON 3.13.0, orjson 3.13.0, ujson 6.1.0, python-rapidjson 1.26,
msgspec 0.23.0 and pyjson5 2.0.1. Reports retain raw samples; private paths and
build-log contents are removed while their original hashes remain available.

The initial preparation README used this run; the follow-up above now supplies
the current table. Earlier reports below
remain historical, with their actual Python versions. Changing from CPython 3.12
to 3.15 prevents treating a cross-run difference as an isolated library speedup.
The cross-library `dumps_bytes` adapter is unchanged: cjson5 produces compact text
then encodes it. The new direct bytes API is measured by the separate service
harness, avoiding an unannounced benchmark protocol change.

### Decoder results

UTF-8 bytes, default decoder options; peak and retained sizes are MiB.

| Workload | 0.1.2, ms | Peak, MiB | Retained, MiB |
| --- | ---: | ---: | ---: |
| Tiny config | 0.00 | 33.3 | 0.0005 |
| 100,000 integers | 4.90 | 43.1 | 3.4333 |
| 100,000 floats | 5.99 | 43.3 | 3.0518 |
| 100,000 small arrays | 20.00 | 66.6 | 11.0627 |
| 100,000 object members | 16.84 | 67.1 | 10.9994 |
| 100,000 Unicode strings | 10.64 | 77.7 | 11.0203 |
| 10,000 nested records | 10.91 | 52.1 | 7.0341 |
| One long string | 4.36 | 56.6 | 3.4335 |
| Depth 100 | 0.01 | 33.4 | 0.0061 |
| JSON5 config | 0.00 | 33.7 | 0.0005 |
| 10,000 JSON5 records | 12.40 | 52.1 | 7.0341 |

### Encoder results

Compact UTF-8 bytes, using the existing text-to-UTF-8 adapter.

| Workload | 0.1.2, ms | Peak, MiB | Retained, MiB |
| --- | ---: | ---: | ---: |
| Tiny config | 0.00 | 33.3 | 0.0001 |
| 100,000 integers | 2.55 | 39.7 | 0.5616 |
| 100,000 floats | 2.63 | 41.4 | 0.8176 |
| 100,000 small arrays | 8.93 | 57.4 | 1.7061 |
| 100,000 object members | 5.68 | 57.2 | 1.6001 |
| 100,000 Unicode strings | 8.67 | 70.9 | 1.8968 |
| 10,000 nested records | 5.80 | 47.4 | 1.2078 |
| One long string | 6.20 | 54.7 | 1.6213 |
| Depth 100 | 0.01 | 33.5 | 0.0002 |

### Service response measurements

The [fresh 0.1.2 service report](../benchmarks/results/service-0.1.2-python315.json)
uses the same measured commit and build, with five alternating timing samples.
It tests an 84,601-character synthetic 100-entity response with datetime/date/UUID
values, an unused default hook, default replacements, strict syntax, small calls
and direct native bytes output. Output is checked against the same compact JSON.

| Service operation | 0.1.2 median, µs |
| --- | ---: |
| Small encode | 0.88 |
| Small decode | 1.31 |
| Page, plain values | 247.72 |
| Page, unused default hook | 249.95 |
| Page, default replacements | 608.82 |
| Page, native common types | 371.48 |
| Page, direct bytes with native types | 367.15 |
| Page decode, UTF-8 bytes | 112.87 |
| Page decode, strict JSON text | 105.49 |

See [the earlier matched-Python comparison](performance.md#service-response-workloads)
for before/after optimization evidence on CPython 3.12.8. The 3.15 measurements
stand on their own and do not establish hs-utils HTTP throughput/p99 or universal
parity with any reference library. Dataclass introspection and custom tzinfo may
execute Python, and explicit caps/sorting can select the general snapshot.

## Stable 0.1.1 development build

These measurements use the rebuilt `0.1.1` checkout on
`codex/release-0.1.1-preparation`, before merge, tagging or publication. The clean
measured source commit is `bfde40f9b7458734fadbd3210f7eeddaf310d6a1`. A separate worktree and
virtual environment exclude concurrent uncommitted work in the primary checkout.
Later preparation commits change only documentation and retained reports;
library sources and build inputs are unchanged.

The [stable development report](../benchmarks/results/development-0.1.1-2026-12-18.json)
retains all 368 rows across eight libraries, five fresh-process timing samples
and three independent memory probes per row. The README uses this run for all
eight libraries. The unpromoted 0.1.0 preparation report and older RC reports
remain separately labelled below.

### Decoder results

UTF-8 bytes, default decoder options.

| Workload | 0.1.1, ms | Peak, MiB | Retained, MiB |
| --- | ---: | ---: | ---: |
| Tiny config | 0.0045 | 31.0 | 0.0005 |
| 100,000 integers | 4.38 | 41.2 | 3.4333 |
| 100,000 floats | 5.56 | 40.9 | 3.0518 |
| 100,000 small arrays | 18.75 | 66.2 | 11.0627 |
| 100,000 object members | 16.11 | 65.2 | 10.9994 |
| 100,000 Unicode strings | 9.42 | 75.9 | 11.0203 |
| 10,000 nested records | 10.91 | 50.0 | 7.0341 |
| One long string | 3.66 | 54.6 | 3.4335 |
| Depth 100 | 0.0098 | 31.6 | 0.0061 |
| JSON5 config | 0.0045 | 31.4 | 0.0005 |
| 10,000 JSON5 records | 12.14 | 50.0 | 7.0341 |

### Encoder results

Compact UTF-8 bytes, including text-to-UTF-8 conversion.

| Workload | 0.1.1, ms | Peak, MiB | Retained, MiB |
| --- | ---: | ---: | ---: |
| Tiny config | 0.0045 | 31.6 | 0.0001 |
| 100,000 integers | 2.58 | 37.8 | 0.5616 |
| 100,000 floats | 2.62 | 39.2 | 0.8176 |
| 100,000 small arrays | 9.02 | 52.8 | 1.7061 |
| 100,000 object members | 5.54 | 54.8 | 1.6001 |
| 100,000 Unicode strings | 8.45 | 69.9 | 1.8968 |
| 10,000 nested records | 5.60 | 45.0 | 1.2078 |
| One long string | 6.14 | 52.5 | 1.6213 |
| Depth 100 | 0.0121 | 31.1 | 0.0002 |

### Build and measurement details

The host is an Apple M1 Max with 64 GiB RAM, macOS 27.2.1 arm64 and
GIL-enabled CPython 3.12.8. The harness captured CPU and RAM metadata directly.
References are stdlib json 3.12.8, MeteorJSON 3.13.0, orjson 3.13.0, ujson 6.1.0,
python-rapidjson 1.26, msgspec 0.23.0 and pyjson5 2.0.1. The default suite uses
count 100,000, five timing samples, 50 ms target batches and three memory probes.
Records contain 10,000 nested records. Timing runs sequentially without overlap
with this release's builds, tests or profiling; other desktop activity is not
controlled. A process check found no other local benchmark/build tasks at start.

The report identifies the local checkout and records package/native/harness hashes
and the forced native build log digest. Each cjson5 child verifies package hashes.
The shared verifier passed in the isolated worktree before measurement. These are
observations from one development host, not measurements of published wheels or
new platform evidence. Portable compilers and flags can differ. Peak memory
includes the whole process; retained size estimates distinct result objects.
Async calls, custom hooks and concurrency are outside this suite. Raw logs remain
outside the repository; the committed copy removes paths and build-log contents
while retaining original digests. Follow the [release benchmark procedure](#benchmark-the-upcoming-release)
for later releases; do not relabel historical reports.

## Stable 0.1.0 development build

This preparation version was held at TestPyPI after rendered README links
returned 404. It was not promoted to production PyPI; the corrected first
public stable version is 0.1.1. These original measurements remain historical.

These measurements run the rebuilt `0.1.0` checkout on `codex/release-0.1.0`,
before merge, tagging or publication. The measured source commit is
`9c6c58893e9dbcab24f65de4d677cc027105f8f4`. Later preparation commits change
only documentation and retained reports; library and build inputs are unchanged.

The [stable development report](../benchmarks/results/development-0.1.0-2026-12-18.json)
retains all 368 rows across eight libraries, five fresh-process timing samples
and three independent memory probes per row. The README uses this run for all
eight libraries. Earlier RC measurements remain separately labelled below.

### Decoder results

UTF-8 bytes, default decoder options.

| Workload | 0.1.0, ms | Peak, MiB | Retained, MiB |
| --- | ---: | ---: | ---: |
| Tiny config | 0.0045 | 31.2 | 0.0005 |
| 100,000 integers | 4.39 | 41.2 | 3.4333 |
| 100,000 floats | 5.57 | 40.9 | 3.0518 |
| 100,000 small arrays | 18.85 | 65.6 | 11.0627 |
| 100,000 object members | 16.34 | 65.2 | 10.9994 |
| 100,000 Unicode strings | 9.51 | 76.4 | 11.0203 |
| 10,000 nested records | 10.94 | 50.3 | 7.0341 |
| One long string | 3.59 | 54.5 | 3.4335 |
| Depth 100 | 0.0097 | 31.1 | 0.0061 |
| JSON5 config | 0.0045 | 31.5 | 0.0005 |
| 10,000 JSON5 records | 12.16 | 49.7 | 7.0341 |

### Encoder results

Compact UTF-8 bytes, including text-to-UTF-8 conversion.

| Workload | 0.1.0, ms | Peak, MiB | Retained, MiB |
| --- | ---: | ---: | ---: |
| Tiny config | 0.0046 | 31.3 | 0.0001 |
| 100,000 integers | 2.56 | 37.8 | 0.5616 |
| 100,000 floats | 2.62 | 39.4 | 0.8176 |
| 100,000 small arrays | 8.93 | 54.2 | 1.7061 |
| 100,000 object members | 5.44 | 54.3 | 1.6001 |
| 100,000 Unicode strings | 8.46 | 67.9 | 1.8968 |
| 10,000 nested records | 5.60 | 46.1 | 1.2078 |
| One long string | 6.08 | 52.8 | 1.6213 |
| Depth 100 | 0.0120 | 31.4 | 0.0002 |

### Build and measurement details

The host is an Apple M1 Max with 64 GiB RAM, macOS 27.2.1 arm64 and
GIL-enabled CPython 3.12.8. CPU/RAM detection was blocked in the benchmark
sandbox; those raw fields remain null, and a separate host `sysctl` check
confirmed the CPU and RAM above. References are stdlib json 3.12.8,
MeteorJSON 3.13.0, orjson 3.13.0, ujson 6.1.0, python-rapidjson 1.26,
msgspec 0.23.0 and pyjson5 2.0.1. The default suite uses count 100,000,
five timing samples, 50 ms target batches and three memory probes. Records
contain 10,000 nested records. No builds, tests or profiling overlap timing.

The report identifies a local checkout and records package/native/harness hashes
and the forced native build log digest. Each cjson5 child verifies package hashes.
The shared verifier passed before measurement. These are observations from one
development host, not measurements of published wheels or new platform evidence.
Portable wheel compilers and flags can differ. Peak memory includes the whole
process; retained size estimates distinct result objects. Async calls, custom
hooks and concurrency are outside this suite. Raw logs remain outside the
repository; the committed copy removes paths and build-log contents, retaining
original digests. Follow the [release benchmark procedure](#benchmark-the-upcoming-release)
for later releases; do not relabel historical reports.

## Upcoming rc5 development build

The fifth release candidate was `0.1.0rc5`. These measurements ran the rebuilt
development checkout on `codex/prepare-rc5-readme-release`, before merge or PyPI
publication. The measured source commit is
`e21735fbe56865f73804f39839a9cec24f55e80f`. Later documentation commits retain
that identity; library sources and the benchmark harness are unchanged.

The [rc5 development report](../benchmarks/results/development-rc5-2026-12-18.json)
retains all 368 rows across eight libraries, including each timing, peak memory
and retained-size sample. The rc5 README used this report for all eight libraries; the current README
uses the separately retained stable 0.1.0 report. Historical published-wheel comparisons remain in the sections
below; they are not relabelled as rc5 results.

### Decoder results

UTF-8 bytes, default decoder options.

| Workload | rc5, ms | Peak, MiB | Retained, MiB |
| --- | ---: | ---: | ---: |
| Tiny config | 0.0045 | 31.1 | 0.0005 |
| 100,000 integers | 4.42 | 41.3 | 3.4333 |
| 100,000 floats | 5.50 | 41.2 | 3.0518 |
| 100,000 small arrays | 18.40 | 65.0 | 11.0627 |
| 100,000 object members | 16.05 | 65.3 | 10.9994 |
| 100,000 Unicode strings | 9.36 | 76.0 | 11.0203 |
| 10,000 nested records | 11.00 | 50.2 | 7.0341 |
| One long string | 3.52 | 54.4 | 3.4335 |
| Depth 100 | 0.0097 | 31.2 | 0.0061 |
| JSON5 config | 0.0045 | 31.3 | 0.0005 |
| 10,000 JSON5 records | 12.22 | 49.8 | 7.0341 |

### Encoder results

Compact UTF-8 bytes, including text-to-UTF-8 conversion.

| Workload | rc5, ms | Peak, MiB | Retained, MiB |
| --- | ---: | ---: | ---: |
| Tiny config | 0.0045 | 31.5 | 0.0001 |
| 100,000 integers | 2.55 | 37.8 | 0.5616 |
| 100,000 floats | 2.64 | 39.1 | 0.8176 |
| 100,000 small arrays | 8.76 | 53.8 | 1.7061 |
| 100,000 object members | 5.52 | 54.1 | 1.6001 |
| 100,000 Unicode strings | 8.47 | 69.8 | 1.8968 |
| 10,000 nested records | 5.52 | 45.8 | 1.2078 |
| One long string | 6.14 | 52.7 | 1.6213 |
| Depth 100 | 0.0121 | 31.3 | 0.0002 |

### Build and measurement details

Measurements use the Apple M1 Max with 64 GiB RAM, macOS 27.2.1 arm64 and
GIL-enabled CPython 3.12.8. References are unchanged: stdlib json 3.12.8,
MeteorJSON 3.13.0, orjson 3.13.0, ujson 6.1.0, python-rapidjson 1.26,
msgspec 0.23.0 and pyjson5 2.0.1. The default suite uses count 100,000,
five fresh-process timing samples per row, 50 ms target batches and three
independent memory probes. Records contain 10,000 nested records. Timings run
sequentially without concurrent builds, tests or profiling.

The report identifies a local checkout, not a downloaded wheel. It records the
package version, source commit/state, package/native hashes, harness hash and
the forced native build log's SHA-256. Each cjson5 subprocess verifies the same
imported package hashes. Shared verification passed before measurement; final
documentation/package checks follow after these results are incorporated.

These are development-build observations on one host, not measurements of a
published rc5 wheel or evidence of new platform support. Local compiler settings
and extension bytes can differ from portable release wheels, including the
historical rc4 build despite unchanged library source. Compare published and
development builds only as an explicitly exploratory comparison. Peak memory
includes the interpreter, inputs and temporary storage; retained size estimates
the distinct Python objects kept in the result. Async, custom hooks and
concurrent calls are outside this synchronous suite.

Repeat with [the upcoming-release procedure](#benchmark-the-upcoming-release)
on the candidate branch before merge. Retain the original report outside the
repository, review/redact a copy, then update the README and current docs in
that same preparation PR. A post-publication wheel run can add separately
labelled evidence without being required to populate this candidate's docs.

## Published rc3 versus rc4

rc4 makes the largest gains on encoding numbers, small arrays and records.
For 10,000 records as UTF-8 bytes, decoding time fell **35%** and encoding
time fell **75%** compared with rc3. Decoding used **25% less peak process
memory** and returned **36% smaller Python objects**. Encoding used **33%
less peak memory**, with the same output bytes.

These measurements use the actual PyPI wheels, downloaded and installed in
separate fresh environments on December 18, 2026 UTC. Both ran on the same
Apple M1 Max with 64 GiB RAM, macOS 27.2.1 arm64 and CPython 3.12.8.
The [rc3 report](../benchmarks/results/published-rc3-2026-12-18.json) and
[rc4 report](../benchmarks/results/published-rc4-2026-12-18.json) retain all
368 rows per version, including the seven reference libraries.

### Decoding

Both packages received the same UTF-8 bytes with default options. Speedup
is rc3 time divided by rc4 time. Peak memory includes the Python process,
input, reference data, temporary storage and result. Retained size counts
the distinct Python objects reachable from the result.

| Workload | Time rc3 / rc4, ms | Speedup | Peak rc3 / rc4, MiB | Retained rc3 / rc4, MiB |
| --- | ---: | ---: | ---: | ---: |
| Tiny config | 0.0043 / 0.0045 | 0.96× | 31.1 / 31.6 | 0.0005 / 0.0005 |
| 100,000 integers | 8.57 / 4.43 | 1.94× | 52.7 / 41.1 | 3.43 / 3.43 |
| 100,000 floats | 10.65 / 5.75 | 1.85× | 53.5 / 41.0 | 3.05 / 3.05 |
| 100,000 small arrays | 26.86 / 18.94 | 1.42× | 104.7 / 64.8 | 11.06 / 11.06 |
| 100,000 object members | 21.19 / 16.23 | 1.31× | 79.4 / 65.5 | 11.00 / 11.00 |
| 100,000 Unicode strings | 11.00 / 9.65 | 1.14× | 84.3 / 75.8 | 11.02 / 11.02 |
| 10,000 nested records | 16.47 / 10.77 | 1.53× | 66.5 / 49.6 | 10.92 / 7.03 |
| One long string | 3.61 / 3.60 | 1.00× | 54.5 / 54.3 | 3.43 / 3.43 |
| Depth 100 | 0.0096 / 0.0097 | 0.99× | 31.5 / 31.3 | 0.0061 / 0.0061 |
| JSON5 config | 0.0044 / 0.0046 | 0.97× | 31.5 / 31.4 | 0.0005 / 0.0005 |
| 10,000 JSON5 records | 20.07 / 12.34 | 1.63× | 66.8 / 49.9 | 10.92 / 7.03 |

Text input showed similar improvements for large inputs. Records went from
16.33 to 10.79 ms and from 65.7 to 50.2 MiB peak memory. The decoded records
use 7.03 MiB in either input mode, down from 10.92 MiB in rc3. Repeated
short names and values can share strings within a call.

The one-element-list check also passed. For 100,000 `[0]` lists, both wheels
return 6.87 MiB of objects, with no spare list capacity introduced by rc4.
Byte-input time fell from 16.33 to 10.86 ms and peak memory from 69.3 to
52.3 MiB. Separate [rc3](../benchmarks/results/published-rc3-2026-12-18-singletons.json)
and [rc4](../benchmarks/results/published-rc4-2026-12-18-singletons.json)
reports include both text and bytes input.

### Encoding

These rows produce compact UTF-8 bytes. The benchmark includes UTF-8
conversion for libraries that return text.

| Workload | Time rc3 / rc4, ms | Speedup | Peak rc3 / rc4, MiB | Retained rc3 / rc4, MiB |
| --- | ---: | ---: | ---: | ---: |
| Tiny config | 0.0052 / 0.0045 | 1.16× | 31.3 / 31.3 | 0.0001 / 0.0001 |
| 100,000 integers | 20.46 / 2.60 | 7.88× | 51.7 / 37.5 | 0.56 / 0.56 |
| 100,000 floats | 35.93 / 2.64 | 13.61× | 58.5 / 39.0 | 0.82 / 0.82 |
| 100,000 small arrays | 44.81 / 8.91 | 5.03× | 113.7 / 54.6 | 1.71 / 1.71 |
| 100,000 object members | 30.95 / 5.43 | 5.70× | 82.3 / 54.3 | 1.60 / 1.60 |
| 100,000 Unicode strings | 15.36 / 9.01 | 1.71× | 82.5 / 68.4 | 1.90 / 1.90 |
| 10,000 nested records | 23.02 / 5.66 | 4.07× | 67.1 / 45.0 | 1.21 / 1.21 |
| One long string | 8.07 / 6.13 | 1.32× | 60.7 / 52.7 | 1.62 / 1.62 |
| Depth 100 | 0.0156 / 0.0112 | 1.39× | 31.1 / 31.2 | 0.0002 / 0.0002 |

The float array contains exact multiples of 0.125. Its 13.61× encoding
speedup reflects values supported by the new native conversion path.
Floats that require the formatting fallback can behave differently.
Default and compact-text modes are retained in the reports. For example,
record encoding fell from 22.45 to 6.29 ms with default formatting and from
22.98 to 5.61 ms for compact text. Encoded sizes and spellings matched rc3
in every row, so retained output sizes stayed the same.

### Small changes and limits

rc4 had a lower median in 46 of the 49 cjson5 rows. Three byte-input rows
were slower. Tiny JSON went from about 4.3 to 4.5 microseconds (+3.7%),
tiny JSON5 from 4.4 to 4.6 microseconds (+3.0%) and depth 100 from 9.6 to
9.7 microseconds (+1.1%). The tiny JSON sample ranges were separate in
this run. The JSON5 and deep ranges overlapped. Long-string decoding
changed by less than 0.4%, also with overlapping ranges.

Retained size never grew in any cjson5 row. Process peaks near the roughly
31 MiB interpreter baseline varied slightly in both directions. A lower
retained size does not predict how much RSS the allocator returns to the OS.

The reference libraries' geometric mean latency changes ranged from −0.3%
to +0.2%. This provides a check on host drift, with no statistical confidence
interval implied. Runs were sequential. These observations cover synchronous
calls with default policies on one Python version and host. They do not
measure async throughput, custom hooks, concurrent calls, cold imports,
invalid-input handling or other platforms. Each wheel includes its release's
published compiler settings, so the comparison measures what users install.

### Versions, package identity and verification

The seven references were unchanged in both environments. They were
Python's `json` 3.12.8, MeteorJSON 3.13.0, orjson 3.13.0, ujson 6.1.0,
python-rapidjson 1.26, msgspec 0.23.0 and pyjson5 2.0.1. The historical comparison
below uses this rc4 run for every reference and the paired rc3 baseline.
The [current README comparison](../README.md#speed-and-memory) uses the
[upcoming rc5 development build](#upcoming-rc5-development-build).

| Package | Wheel | SHA-256 |
| --- | --- | --- |
| 0.1.0rc3 | `cjson5-0.1.0rc3-cp312-cp312-macosx_11_0_arm64.whl` | `0a3a3e0758cffd166309d3e9ee2059d614fbb4154727d4a110fc049214c2898a` |
| 0.1.0rc4 | `cjson5-0.1.0rc4-cp312-cp312-macosx_11_0_arm64.whl` | `5b78deb0da9b5304657c1776b5fc692954ceb43bf4ef801994baa692855a12ae` |

The runner verified each wheel against pip's installation report and the
imported Python modules and native extension. Every cjson5 subprocess
matched the parent's package hashes. The benchmark checkout was clean at
`e11e38664967b5efb11900380496f8f44c43969c`; that commit identifies the runner,
while the wheel hashes identify the measured packages. Host compiler metadata
does not describe how the downloaded wheels were compiled.

Before timing, both wheels passed their own tagged release's installed
semantic and async tests, 75 tests for rc3 and 87 for rc4. All benchmark
capability probes matched. The strict comparison accepted the host, reference
versions and sampling settings without a context override. Source hashes,
return types, encoded hashes and sizes matched across every corresponding row.
The archived copies remove local paths and other identifying metadata while
preserving all measurements, package hashes and artifact identities.

### Repeat the comparison

Use the [installed-wheel procedure](#compare-a-candidate) with `rc3 rc4`.
Keep the default count 100,000, five timing rounds, 50 ms target batches and
three fresh-process memory probes. Each full run took about 7½ minutes.
Stop competing workloads and run the packages sequentially. Retain the
original reports outside the checkout before sanitizing copies for sharing.
Compare the saved results with the same current runner.

```sh
.venv/bin/python benchmarks/libraries.py --compare benchmarks/results/published-rc3-2026-12-18.json benchmarks/results/published-rc4-2026-12-18.json
```

To repeat the separate list check in each installed environment, select
`--libraries cjson5 --case singletons --operation loads_str --operation loads_bytes`
with the same count and sampling settings. Pass that environment's
`--installed-package`, `--installation-report` and `--wheel` arguments as in
the full run. The original corpus and protocol remain at version 1, and
retained size uses version 1.

## Encoder improvements after rc3

This local experiment uses the published rc3 wheel as the baseline. A fresh
rc3 measurement, an unchanged local rc3 build and the candidate each ran the
same nine workloads in default text, compact text and compact UTF-8 modes.
The three references were stdlib json 3.12.8, MeteorJSON 3.13.0 and pyjson5 2.0.1.
Each report has 108 rows with count 100,000, five timing rounds, 50 ms target
batches and three independent RSS probes. The host was the same M1 Max,
64 GiB, macOS 27.2.1 arm64 and CPython 3.12.8. Runs were sequential with other
profiling, tests and builds stopped during timing.

Native CPU sampling identified scalar reparsing and output appends as useful
targets. The candidate validates literal tokens with the existing scanner
without allocating parser nodes, copies Unicode ranges in bulk and appends
string runs and escapes in batches. Indexed deque blocks avoid node-vector
relocation during encoder graph growth. Synchronous output normally uses UTF-8.
Large unescaped Unicode fields retain UTF-32 to avoid an encoding/decoding
round trip. The async output transfer remains UTF-32, using the shared renderer.

### Comparison with the published wheel

| Compact UTF-8 workload | rc3 median ms | Candidate median ms | Latency reduction | rc3 / candidate peak RSS MiB |
| --- | ---: | ---: | ---: | ---: |
| Tiny config | 0.0052 | 0.0050 | 3.5% | 30.6 / 30.8 |
| 100,000 integers | 20.73 | 13.87 | 33.1% | 51.2 / 50.1 |
| 100,000 floats | 36.04 | 29.17 | 19.1% | 56.6 / 53.0 |
| 100,000 small arrays | 44.26 | 36.31 | 18.0% | 113.9 / 92.6 |
| 100,000 object members | 31.12 | 23.26 | 25.3% | 82.7 / 72.5 |
| 100,000 Unicode strings | 15.17 | 15.00 | 1.1% | 82.1 / 81.1 |
| 10,000 nested records | 22.53 | 19.22 | 14.7% | 66.6 / 60.4 |
| One long string | 8.15 | 7.03 | 13.7% | 60.4 / 60.7 |
| Depth 100 | 0.0158 | 0.0155 | 2.0% | 31.0 / 30.8 |

Record byte-output latency fell 14.7% and process peak RSS fell 9.2%.
Small-array byte-output latency fell 18.0% and peak RSS fell 18.7%.
For default ASCII output, long-string peak RSS fell from 76.5 to 54.2 MiB,
with overlapping timing ranges. Unicode-string default output took 18.07 ms
versus rc3's 20.20 ms, and peak RSS fell from 97.3 to 77.8 MiB.

Compact Unicode-string latency changed by only 1.1%, with overlapping sample
ranges. Long-string byte-output memory was essentially flat at 60.4 versus
60.7 MiB. Depth-100 default-text latency increased 2.0%, also with overlapping
ranges. Tiny and deep cases remain close to the process memory baseline.
The reference libraries' geometric mean latency changes ranged from −0.6% to
+1.1% across their rows. These are sample observations, not confidence intervals.

### Reproduction and evidence

The [rc3 wheel report](../benchmarks/results/encoder-next-2026-12-17-rc3.json)
retains the exact package artifact identity. The
[unchanged local build](../benchmarks/results/encoder-next-2026-12-17-before.json)
and [candidate](../benchmarks/results/encoder-next-2026-12-17-after.json) retain
original build-log and extension hashes. They report version 0.1.0rc3, with the
candidate identified by dirty Git status and its extension hash. The source
checkout was based on `489b670`. No new release version was assigned.

Use the installed-wheel setup above for the published baseline. Apply these
selections to each build, changing the label, output directory and build log
as appropriate. Force-build the checkout before each local run as described
in the baseline procedure.

```sh
/tmp/cjson5-rc3/bin/python benchmarks/libraries.py --installed-package --installation-report /tmp/rc3-install.json --wheel /tmp/cjson5-rc3/wheels/cjson5-*.whl --libraries cjson5 json meteorjson pyjson5 --operation dumps_default --operation dumps_text --operation dumps_bytes --machine-id m1-max-64g --label rc3 --output /tmp/encoder-rc3
.venv/bin/python benchmarks/libraries.py --libraries cjson5 json meteorjson pyjson5 --operation dumps_default --operation dumps_text --operation dumps_bytes --machine-id m1-max-64g --label before --build-log /tmp/build-before.txt --output /tmp/encoder-before
.venv/bin/python benchmarks/libraries.py --compare benchmarks/results/encoder-next-2026-12-17-before.json benchmarks/results/encoder-next-2026-12-17-after.json
.venv/bin/python benchmarks/libraries.py --compare benchmarks/results/encoder-next-2026-12-17-rc3.json benchmarks/results/encoder-next-2026-12-17-after.json --allow-context-change
```

The published-wheel comparison requires an explicit context opt-in because its
package mode changes from installed to checkout. This was the only reported
context difference. The unchanged-local-build comparison passed strict context
checks and confirmed lower compact-byte latency on all nine workloads.
For records it measured 23.05 to 19.22 ms and 67.1 to 60.4 MiB. The local control
helps separate source improvements from differences in the published build.

All three reports matched semantic probes, source hashes, output hashes/sizes
and transport types. Only identifying metadata was redacted.
Local verification passed 127 Python tests, three native checks, archive checks
and fresh wheel/source installations. Native and binding ASan/UBSan passed,
including 40,000 seeded parser fuzz/mutation cases and literal-scanner parity.
A further 7,500 comparisons against the published wheel matched output and
limit-error results across Unicode, formatting and output-size boundaries.

This measures default synchronous encoding of built-in graphs. Async throughput,
concurrent GIL contention and custom-callback performance were not measured.
The shared async renderer has semantic, cancellation and sanitizer coverage.
Public Python signatures, format rules and character-based size limits remain
unchanged. Cross-platform CI was not run for this local candidate.


### Comparison with all eight libraries

A fresh paired run expands the comparison to all seven pinned references.
The [published rc3 baseline](../benchmarks/results/encoder-libraries-2026-12-17-rc3.json)
and [candidate report](../benchmarks/results/encoder-libraries-2026-12-17-candidate.json)
each contain 216 rows across nine workloads and three output modes. The native
candidate source is unchanged from the experiment above and was checked against
the sanitizer-tested source. It was force-rebuilt before this run, and its
new extension fingerprint and original build-log hash are retained.

Both runs used the same M1 Max, macOS 27.2.1 arm64 and CPython 3.12.8, count
100,000, five timing rounds, 50 ms target batches and three independent RSS
probes. They ran sequentially without builds, tests or profiling during timing.

For 10,000 nested records, compact UTF-8 output measured:

| Library | Tested version | Median ms | Peak process RSS MiB |
| --- | --- | ---: | ---: |
| cjson5 published rc3 | 0.1.0rc3 | 22.60 | 66.9 |
| cjson5 candidate | 0.1.0rc3 (local source) | 18.98 | 60.0 |
| MeteorJSON | 3.13.0 | 2.07 | 37.8 |
| stdlib json | 3.12.8 (stdlib) | 10.91 | 38.8 |
| orjson | 3.13.0 | 1.33 | 37.7 |
| ujson | 6.1.0 | 6.29 | 38.8 |
| python-rapidjson | 1.26 | 5.87 | 38.8 |
| msgspec | 0.23.0 | 1.70 | 38.3 |
| pyjson5 | 2.0.1 | 11.50 | 38.0 |

In this paired run, the candidate reduced record latency by
16.0% and process peak RSS by
10.3% relative to the published rc3 wheel.
The table also shows the remaining latency and memory gap to the reference
libraries on this workload.

Across all nine workloads, candidate-run median milliseconds for compact UTF-8
output were:

| Workload | cjson5 candidate | MeteorJSON | stdlib json | orjson | ujson | python-rapidjson | msgspec | pyjson5 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Tiny config | 0.0050 | 0.0002 | 0.0020 | 0.0001 | 0.0008 | 0.0011 | 0.0001 | 0.0007 |
| 100K integers | 14.01 | 0.45 | 5.31 | 0.34 | 1.35 | 5.47 | 0.56 | 9.34 |
| 100K floats | 29.14 | 2.03 | 19.52 | 2.34 | 7.06 | 20.09 | 3.88 | 2.78 |
| 100K small arrays | 36.29 | 1.79 | 15.74 | 1.30 | 7.42 | 9.41 | 2.08 | 31.45 |
| 100K object members | 23.15 | 2.08 | 9.87 | 1.17 | 5.08 | 6.78 | 1.26 | 13.72 |
| 100K Unicode strings | 15.16 | 0.68 | 7.71 | 0.64 | 8.32 | 6.70 | 1.00 | 6.38 |
| 10K nested records | 18.98 | 2.07 | 10.91 | 1.33 | 6.29 | 5.87 | 1.70 | 11.50 |
| One long string | 7.08 | 3.67 | 3.80 | 3.49 | 3.95 | 6.02 | 1.31 | 4.97 |
| Depth 100 | 0.0156 | 0.0015 | 0.0106 | 0.0011 | 0.0043 | 0.0032 | 0.0013 | 0.0186 |

The reports also retain default-text and compact-text latency, all sample ranges,
output sizes and peak RSS for every workload/library pair. The comparison targets
the same return type. UTF-8 conversion is included for text-returning libraries.
Escaping remains library-specific, including pyjson5's ASCII/HTML escaping.
Default mode retains each library's native whitespace and return type.
All timed values are finite, mutually supported built-in graphs. msgspec uses
generic Python values. These capability probes are not a conformance audit.

All 216 corresponding rows matched source hashes, output hashes/sizes and
transport types between the baseline and candidate runs. Semantic probes
matched per library. Output bytes may differ between libraries. Reference
versions stayed fixed, and their geometric mean latency changes ranged from
−0.3% to +0.8% across their rows. Only the installed-to-checkout package mode
required an explicit context opt-in. This does not eliminate sequential-run
bias or establish confidence intervals.

To reproduce, use the same installed rc3 setup and local forced-build procedure
above. Omit `--libraries` to select all eight, or pass them explicitly:

```sh
/tmp/cjson5-rc3/bin/python benchmarks/libraries.py --installed-package --installation-report /tmp/rc3-install.json --wheel /tmp/cjson5-rc3/wheels/cjson5-*.whl --libraries cjson5 meteorjson json orjson ujson rapidjson msgspec pyjson5 --operation dumps_default --operation dumps_text --operation dumps_bytes --machine-id m1-max-64g --label encoder-all-rc3 --output /tmp/encoder-all-rc3
.venv/bin/python benchmarks/libraries.py --libraries cjson5 meteorjson json orjson ujson rapidjson msgspec pyjson5 --operation dumps_default --operation dumps_text --operation dumps_bytes --machine-id m1-max-64g --label encoder-all-candidate --build-log /tmp/build-candidate.txt --output /tmp/encoder-all-candidate
.venv/bin/python benchmarks/libraries.py --compare benchmarks/results/encoder-libraries-2026-12-17-rc3.json benchmarks/results/encoder-libraries-2026-12-17-candidate.json --allow-context-change
```

Both reports retain the original measurements with identifying metadata redacted.
All results are synchronous observations on this one host. Whole-process RSS
includes imports, retained input/reference graphs and results. The performance
and coverage limits of the preceding encoder experiment continue to apply.

## Compact encoder snapshots

For a fresh starting point, a diagnostic build timed three phases of compact
text encoding for 10,000 records. Median time over 11 calls was 8.6 ms to walk
the graph and copy it, 8.8 ms to validate and render it, and 1.8 ms to clear
the nodes. Those timings exclude final Python string construction and come
from a separate instrumented build. They motivated eliminating per-value
allocations throughout the pipeline. Repeating the diagnostic on the new build
measured 4.06 ms for the walk, 3.73 ms for rendering and less than 0.01 ms
to release the two buffers. On 100,000 floats, the walk still took 20.83 ms
and rendering 5.31 ms. The walk includes converting each float to text.

The new [built-in path](../architecture.md#design-direction) stores values in
output order, with child counts and a shared text buffer. It writes signed
integers directly and handles short, unescaped ASCII fields in one pass.
The general snapshot still handles callbacks, sorting and explicit size and
digit limits. Both paths share the same formatting and escaping code.

### Incremental and release comparisons

All three builds identify as 0.1.0rc3. The [local baseline](../benchmarks/results/encoder-compact-2026-12-18-before.json)
is a fresh build of the December 17 candidate, including its uncommitted
changes. The [new build](../benchmarks/results/encoder-compact-2026-12-18-after.json)
adds the compact representation. Both are based on `489b670` and have distinct
extension hashes. The [published wheel](../benchmarks/results/encoder-compact-2026-12-18-rc3.json)
was remeasured separately. The following reductions use the **local baseline**
to isolate the incremental effect.

| Compact UTF-8 workload | Published rc3 ms | Local before ms | Local after ms | Latency reduction | Local peak RSS MiB, before → after |
| --- | ---: | ---: | ---: | ---: | ---: |
| Tiny config | 0.0053 | 0.0050 | 0.0046 | 9.1% | 30.8 → 30.8 |
| 100,000 integers | 20.60 | 13.89 | 2.46 | 82.3% | 50.4 → 39.7 |
| 100,000 floats | 36.27 | 29.30 | 25.86 | 11.7% | 52.5 → 49.3 |
| 100,000 small arrays | 43.75 | 36.06 | 8.66 | 76.0% | 92.7 → 64.0 |
| 100,000 object members | 30.75 | 23.01 | 5.49 | 76.2% | 72.7 → 63.7 |
| 100,000 Unicode strings | 14.85 | 14.92 | 10.64 | 28.6% | 79.2 → 73.0 |
| 10,000 nested records | 22.69 | 18.83 | 7.86 | 58.3% | 60.5 → 57.2 |
| One long string | 8.12 | 7.07 | 6.24 | 11.7% | 60.4 → 55.7 |
| Depth 100 | 0.0159 | 0.0155 | 0.0117 | 24.9% | 31.2 → 30.8 |

All 27 median latencies decreased, including default text and compact text.
For records, default text fell from 19.08 to 8.47 ms and compact text from
19.23 to 7.81 ms. Compact bytes include encoding the returned Python string
as UTF-8. The largest drop in whole-process peak RSS was for small arrays,
down 30.9% in compact byte mode. Tiny and deep inputs stay close to the process
baseline. Float conversion still uses CPython's representation and validates
each spelling. It remains a candidate for further profiling.

The three runs used the same M1 Max, macOS 27.2.1 arm64 and CPython 3.12.8,
with count 100,000, five timing rounds, 50 ms target batches and three
independent memory probes. Measurements are medians from sequential runs on
one host. RSS includes the interpreter, inputs and results. The reports retain
all timing and RSS samples with identifying metadata removed. All 27 rows
matched source and output hashes, lengths and return types. Semantic probes
also matched. The local comparison passed strict context checks. The wheel
comparison differs only in installed versus checkout mode.

Use the [same build and wheel setup](#reproduction-and-evidence) and select
only `--libraries cjson5` for each of these three runs. The first two commands
measure the current checkout. The last two compare the archived runs. Keep
raw and redacted reports separate as described [above](#run-and-retain-a-baseline).

```sh
.venv/bin/python setup.py build_ext --inplace --force > /tmp/compact-build.log 2>&1
.venv/bin/python benchmarks/libraries.py --libraries cjson5 --operation dumps_default --operation dumps_text --operation dumps_bytes --machine-id m1-max-64g --label compact --build-log /tmp/compact-build.log --output /tmp/compact
.venv/bin/python benchmarks/libraries.py --compare benchmarks/results/encoder-compact-2026-12-18-before.json benchmarks/results/encoder-compact-2026-12-18-after.json
.venv/bin/python benchmarks/libraries.py --compare benchmarks/results/encoder-compact-2026-12-18-rc3.json benchmarks/results/encoder-compact-2026-12-18-after.json --allow-context-change
```

### Compact encoder alongside other libraries

A [separate eight-library run](../benchmarks/results/encoder-compact-2026-12-18-libraries.json)
used the same new extension and protocol. For 10,000 nested records encoded
as compact UTF-8 bytes, the results were as follows.

| Library | Tested version | Median ms | Peak process RSS MiB |
| --- | --- | ---: | ---: |
| cjson5 | 0.1.0rc3 (local source) | 7.79 | 57.3 |
| MeteorJSON | 3.13.0 | 2.10 | 37.9 |
| stdlib json | 3.12.8 | 10.84 | 38.7 |
| orjson | 3.13.0 | 1.36 | 37.5 |
| ujson | 6.1.0 | 6.29 | 38.9 |
| python-rapidjson | 1.26 | 5.88 | 39.3 |
| msgspec | 0.23.0 | 1.73 | 38.5 |
| pyjson5 | 2.0.1 | 11.39 | 38.0 |

The compact encoder took less time than stdlib json on integers, arrays,
wide objects and records. It took longer on the other five byte workloads.
Its record peak RSS remained higher than all seven references. The workloads
use common finite values. Library-specific escaping and output conversion
still apply as described in the [first comparison](#comparison-with-all-eight-libraries).
This experiment covers synchronous encoding. It does not measure async
throughput, callbacks or concurrent GIL contention.

Omit `--libraries cjson5` in the measurement command above to include all
references. Against the December 17 local candidate, the strict comparison
matched all 216 source and output hashes, sizes, return types and per-library
semantic probes. Geometric mean timing changes for the seven reference
libraries ranged from −0.3% to +0.5% across their 27 rows each.

```sh
.venv/bin/python benchmarks/libraries.py --compare benchmarks/results/encoder-libraries-2026-12-17-candidate.json benchmarks/results/encoder-compact-2026-12-18-libraries.json
```

## Native float conversion

The preceding profile attributed most float latency to walking the graph
and converting floats to text. For common finite floats the synchronous
encoder now stores a decimal coefficient, sign and place count in the
existing token. This avoids allocating Python strings, copying them to
UTF-32 and scanning them again. The [conversion rules](../architecture.md#design-direction)
retain negative zero and round-trip precision.

The [before](../benchmarks/results/encoder-float-2026-12-18-before.json) and
[after](../benchmarks/results/encoder-float-2026-12-18-after.json) runs used
fresh builds of the compact encoder before and after this change. Both were
local builds of 0.1.0rc3 based on `489b670`. The build logs have the same
digest and the extension hashes differ. The published column reuses the
[rc3 wheel run](../benchmarks/results/encoder-compact-2026-12-18-rc3.json)
from earlier the same day. Reductions are relative to the local baseline.

| Workload | Output | Published rc3 ms | Before ms | After ms | Latency reduction | Peak RSS MiB, before → after |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 100,000 floats | Default text | 36.45 | 26.62 | 3.02 | 88.7% | 47.7 → 39.8 |
| 100,000 floats | Compact text | 36.18 | 26.00 | 2.59 | 90.0% | 47.7 → 40.7 |
| 100,000 floats | Compact UTF-8 | 36.27 | 25.94 | 2.62 | 89.9% | 48.4 → 40.0 |
| 10,000 records | Default text | 22.49 | 8.48 | 6.19 | 27.0% | 57.7 → 54.6 |
| 10,000 records | Compact text | 22.63 | 7.81 | 5.61 | 28.1% | 55.9 → 55.0 |
| 10,000 records | Compact UTF-8 | 22.69 | 7.95 | 5.66 | 28.8% | 57.2 → 55.0 |

In compact byte mode, median peak process RSS fell 17.3% for floats and
4.0% for records. The other seven workloads contain no floats. Across those
21 rows, latency changes ranged from a 3.8% decrease to a 3.4% increase.
The largest increase was depth 100 with default formatting, about 0.4 µs
per call with overlapping sample ranges. Whole-process RSS includes imports,
inputs and output. For example, default wide-object RSS rose from 62.2 to
64.3 MiB. Small differences are sensitive to allocator and process variation.

The host was an M1 Max running macOS 27.2.1 arm64 and CPython 3.12.8. Each
run covered nine workloads and three modes with count 100,000, five timing
rounds, 50 ms target batches and three independent RSS probes. Runs were
sequential. The local comparison passed strict context checks. The rc3 wheel
comparison required only the installed-to-checkout opt-in. All 27 rows
matched input and output hashes, lengths and return types across the three
runs. Semantic probes matched as well.

### Scope of the float results

The float corpus uses multiples of 0.125 and each record has one such score.
These values have short exact decimal expansions. The native conversion
covers signed zero and magnitudes from 1/256 inclusive to 2^53 exclusive.
Other finite values, including those printed in scientific notation, still
use CPython. The benchmark does not measure async encoding, custom defaults,
sorting or explicit output caps, which use the general snapshot.

Repeating the separate phase diagnostic on 100,000 floats measured 0.74 ms
for the walk and conversion, down from 20.83 ms, and 1.79 ms for rendering,
down from 5.31 ms. A separate differential check matched Python's `repr` on
1,932,531 finite values, including neighbors of powers of two, decimal
fractions and random binary64 bit patterns. This is sampled evidence.

An additional in-process diagnostic checked less uniform values. Compact
UTF-8 medians for 100,000 prices in cents fell from 24.69 to 2.83 ms and
for random fractions from 47.47 to 7.49 ms. Large values using scientific
notation were essentially flat at 84.77 and 84.32 ms. These are single-process
timings with output checked against `repr`, separate from the versioned
harness and its independent RSS probes. To repeat on each build, run

```python
import random
import statistics
import timeit
import cjson5

rng = random.Random(20261218)
for name, values in (
    ("eighths", [i * .125 - 6250 for i in range(100000)]),
    ("prices", [(i - 50000) / 100 for i in range(100000)]),
    ("fractions", [rng.random() for _ in range(100000)]),
    ("wide", [rng.uniform(-1e12, 1e12) for _ in range(100000)]),
    ("scientific", [1e120 * rng.random() for _ in range(100000)]),
):
    def encode():
        return cjson5.dumps(values, ensure_ascii=False, separators=(",", ":")).encode()

    assert encode() == ("[" + ",".join(map(repr, values)) + "]").encode()
    samples = timeit.repeat(encode, number=1, repeat=11)
    print(name, statistics.median(samples) * 1000, "ms")
```

### Float conversion alongside other libraries

The [eight-library report](../benchmarks/results/encoder-float-2026-12-18-libraries.json)
uses the same extension as the local after run. The table shows compact UTF-8
output, including conversion to bytes for libraries returning text.

| Library | Version | 100K floats ms | Float peak RSS MiB | 10K records ms | Record peak RSS MiB |
| --- | --- | ---: | ---: | ---: | ---: |
| cjson5 | 0.1.0rc3 (local) | 2.60 | 40.0 | 5.65 | 54.2 |
| MeteorJSON | 3.13.0 | 2.21 | 33.6 | 2.04 | 37.9 |
| stdlib json | 3.12.8 | 19.50 | 34.4 | 10.95 | 38.6 |
| orjson | 3.13.0 | 2.31 | 34.0 | 1.34 | 37.4 |
| ujson | 6.1.0 | 7.16 | 34.5 | 6.41 | 38.9 |
| python-rapidjson | 1.26 | 20.25 | 34.8 | 5.81 | 39.1 |
| msgspec | 0.23.0 | 3.87 | 34.2 | 1.72 | 38.0 |
| pyjson5 | 2.0.1 | 2.82 | 34.1 | 11.44 | 37.7 |

Peak RSS remained higher for cjson5 on both workloads. The comparison with
the previous eight-library run passed strict context checks and matched all
216 corresponding source and output hashes, lengths, return types and
per-library semantic probes. Format policies still differ between libraries.
The reference libraries' geometric mean latency changes ranged from −0.6%
to +0.3% across their 27 rows each.

Use the [compact encoder procedure](#incremental-and-release-comparisons)
to force-build and measure each checkout with `--libraries cjson5`. Omit
that filter for the eight-library run. To compare the redacted reports, run

```sh
.venv/bin/python benchmarks/libraries.py --compare benchmarks/results/encoder-float-2026-12-18-before.json benchmarks/results/encoder-float-2026-12-18-after.json
.venv/bin/python benchmarks/libraries.py --compare benchmarks/results/encoder-compact-2026-12-18-rc3.json benchmarks/results/encoder-float-2026-12-18-after.json --allow-context-change
.venv/bin/python benchmarks/libraries.py --compare benchmarks/results/encoder-compact-2026-12-18-libraries.json benchmarks/results/encoder-float-2026-12-18-libraries.json
```

## Encoder memory use

Encoding 10,000 nested records used **17% less peak memory** after this
change. The time stayed about the same. The biggest speed improvement was
on lists of Unicode strings, which took 23% less time to encode.

The encoder makes a temporary copy of the data so it can format the output
while other Python threads run. We shrank most entries in that copy from
16 bytes to 4 and kept short ASCII strings in one byte per character.
The encoder also estimates how much room the output needs. That reduces
the number of times it has to allocate a larger buffer and copy the result.

### What changed for different inputs?

These numbers compare two local builds, just before and after the memory
changes. Both produced the same compact UTF-8 bytes. Lower is better in
both columns.

| Input | Peak memory before → after (MiB) | Time before → after (ms) |
| --- | ---: | ---: |
| 10,000 nested records | 54.5 → 45.2 | 5.68 → 5.60 |
| 100,000 small arrays | 64.2 → 53.6 | 8.65 → 8.82 |
| Object with 100,000 keys | 63.9 → 54.3 | 5.48 → 5.44 |
| 100,000 Unicode strings | 73.8 → 68.3 | 10.72 → 8.25 |
| One long string | 55.4 → 52.1 | 6.21 → 6.09 |
| 100,000 integers | 38.4 → 37.7 | 2.46 → 2.60 |
| 100,000 floats | 40.0 → 38.7 | 2.61 → 2.65 |

Peak memory includes Python, the input and the result. To see how much
headroom a call needed, we also measured how far the process climbed above
its previous peak. For records that fell from 14.6 to 5.8 MiB. For small
arrays it fell from 15.4 to 6.0 MiB. This measure can miss memory that
Python reuses, so it doesn't tell us exactly how many bytes the encoder allocated.

All seven inputs above used less peak memory with default text, compact
text and compact bytes. The tradeoff was clearest on integer lists, which
took 5.5% longer to encode as bytes. For tiny inputs and 100 levels of
nesting, neither build raised the median process peak during encoding.

### How we measured

We used an Apple M1 Max with 64 GiB of RAM, macOS 27.2.1 and CPython 3.12.8.
Times are medians of five rounds. Memory is the median peak resident set
size from three separate processes. The [before](../benchmarks/results/encoder-memory-2026-12-18-before.json)
and [after](../benchmarks/results/encoder-memory-2026-12-18-after.json)
reports contain all nine inputs in all three output modes. Both builds
identify as 0.1.0rc3. They include local changes since the published wheel.

We also ran a [comparison with all eight libraries](../benchmarks/results/encoder-memory-2026-12-18-libraries.json).
Each record contains a name, ID, score, flag, tags and a nested dictionary.
The clock includes converting text to UTF-8 bytes. All libraries received
the same Python data. The development build took 5.58 ms and peaked at
45.5 MiB in that run. The [published rc3 result](../benchmarks/results/encoder-compact-2026-12-18-rc3.json)
comes from a separate run on the same machine that day.

We tested cjson5 0.1.0rc3 and the local development build alongside Python
3.12.8’s `json`, MeteorJSON 3.13.0, orjson 3.13.0, ujson 6.1.0,
python-rapidjson 1.26, msgspec 0.23.0 and pyjson5 2.0.1.

To repeat the test, use the [build instructions](#incremental-and-release-comparisons)
and choose a new output directory for each run. Omit `--libraries cjson5`
to include the other libraries. To check the saved results, run

```sh
.venv/bin/python benchmarks/libraries.py --compare benchmarks/results/encoder-memory-2026-12-18-before.json benchmarks/results/encoder-memory-2026-12-18-after.json
.venv/bin/python benchmarks/libraries.py --compare benchmarks/results/encoder-float-2026-12-18-libraries.json benchmarks/results/encoder-memory-2026-12-18-libraries.json
```

## Decoder speed and memory

Reading 10,000 nested records from UTF-8 bytes took **28% less time** and
used **21% less peak memory** after the decoder changes. With the same data
written as JSON5, including comments, bare keys and trailing commas, the
time fell by **34%**.

The biggest savings came on lists. Reading 100,000 integers took half as
long. Reading 100,000 small arrays saved nearly 38 MiB of peak memory.
The decoder now keeps a smaller description of each value and adds it to
its parent as soon as it’s ready. It also reuses repeated field names,
keeps plain ASCII input in one byte per character and converts common
numbers without building a temporary Python string.

### Reading UTF-8 bytes

Both local builds include the earlier encoder changes. Only the second
includes the new decoder.

| Input | Time before → after (ms) | Peak memory before → after (MiB) |
| --- | ---: | ---: |
| 10,000 nested records | 16.07 → 11.54 | 66.5 → 52.6 |
| Same records as JSON5 | 19.70 → 13.04 | 66.2 → 52.4 |
| 100,000 integers | 8.92 → 4.46 | 51.4 → 41.4 |
| 100,000 floats | 10.89 → 5.71 | 54.2 → 43.3 |
| 100,000 small arrays | 26.00 → 18.69 | 105.8 → 67.9 |
| Object with 100,000 keys | 20.96 → 16.95 | 79.2 → 67.2 |
| 100,000 Unicode strings | 10.43 → 9.57 | 83.2 → 75.4 |
| One long escaped string | 3.59 → 3.59 | 54.0 → 54.0 |

Tiny configurations and the long string changed little. The list nested
100 levels deep took about 9% longer, from 9.01 to 9.80 microseconds.
The float test uses multiples of 0.125. Other decimal formats, especially
those with exponents, can give different results.

Python text inputs showed a similar pattern. The nested records went from
15.64 to 11.61 ms and from 65.2 to 51.2 MiB. These results cover synchronous
`loads()` with default options. Async calls and custom hooks use a different
conversion path.

### Comparing the builds

We ran all 11 inputs as both text and bytes on an Apple M1 Max with 64 GiB
of RAM, macOS 27.2.1 and CPython 3.12.8. Times are medians of five rounds.
Memory is the median peak RSS of three fresh processes, including Python,
the input, the reference data and the result. We also checked how much
higher the peak climbed after preparing the input. For the nested JSON
records, that increase fell from 26.8 to 12.5 MiB.

The [before](../benchmarks/results/decoder-compact-2026-12-18-before.json)
and [after](../benchmarks/results/decoder-compact-2026-12-18-after.json) builds
both report version 0.1.0rc3. We also ran the
[published 0.1.0rc3 wheel](../benchmarks/results/decoder-compact-2026-12-18-rc3.json)
separately. It took 16.46 ms and peaked at 66.6 MiB for the nested JSON records.

The [eight-library comparison](../benchmarks/results/decoder-compact-2026-12-18-libraries.json)
used the same local decoder and the [same reference versions as the encoder](#encoder-memory-use).
That run measured 11.34 ms and 52.6 MiB for cjson5. For the JSON5 version
of those records, cjson5 took 12.88 ms and peaked at 52.2 MiB. pyjson5 took
14.03 ms and peaked at 48.2 MiB.

### Repeat the decoder test

Follow the [build instructions](#run-and-retain-a-baseline), then select
the two input formats. Use a fresh output directory for each build.
Omit `--libraries cjson5` to include the other libraries.

```sh
.venv/bin/python benchmarks/libraries.py --operation loads_str --operation loads_bytes --libraries cjson5 --machine-id m1-max-64g --label before --build-log /tmp/cjson5-benchmark/build-before.txt --output /tmp/cjson5-benchmark/decode-before
```

To compare the saved runs, use the commands below. The second allows the
change from an installed wheel to a local checkout.

```sh
.venv/bin/python benchmarks/libraries.py --compare benchmarks/results/decoder-compact-2026-12-18-before.json benchmarks/results/decoder-compact-2026-12-18-after.json
.venv/bin/python benchmarks/libraries.py --compare benchmarks/results/decoder-compact-2026-12-18-rc3.json benchmarks/results/decoder-compact-2026-12-18-after.json --allow-context-change
```

## Decoder memory use

Reading 10,000 nested records from UTF-8 bytes used **2.7 MiB less peak
memory** and took **3.5% less time**. The biggest memory saving was on
100,000 small arrays, where the peak fell by 3.5 MiB.

The decoder used to hold the original bytes, a Python string and a private
copy for the parser. For plain ASCII without backslashes, it can now skip
the Python string and release the private copy before building the result.
It also reuses short strings such as repeated tags and region names.

### Results by input

These are UTF-8 byte inputs. Both local builds include the
[earlier decoder improvements](#decoder-speed-and-memory).

| Input | Time before → after (ms) | Peak memory before → after (MiB) |
| --- | ---: | ---: |
| 10,000 nested records | 11.56 → 11.16 | 52.4 → 49.7 |
| Same records as JSON5 | 12.98 → 12.24 | 52.3 → 49.8 |
| 100,000 small arrays | 18.97 → 18.27 | 68.0 → 64.5 |
| Object with 100,000 keys | 16.34 → 16.07 | 67.3 → 65.2 |
| 100,000 integers | 4.47 → 4.41 | 41.7 → 40.6 |
| 100,000 floats | 5.54 → 5.57 | 42.4 → 41.3 |
| 100,000 Unicode strings | 9.52 → 9.49 | 75.9 → 76.4 |
| One long escaped string | 3.61 → 3.59 | 54.0 → 54.2 |

Unicode and escaped strings still need the wider buffer. Their peaks rose
slightly in this run. The two tiny configurations took about 0.2 microseconds
longer to read from bytes. Reading the records from an existing Python
`str` took 10.80 ms, down from 11.52 ms, and the peak fell from 51.1 to
50.0 MiB.

The table shows the whole process, including Python, the input, the reference
data and the result. We also measured how far the peak rose after preparing
the input. For the nested JSON records, that increase fell from 12.47 to
10.03 MiB. Python can reuse memory, so this only estimates how much extra
room a call needs.

### Measurements and reports

We used the [same decoder test](#repeat-the-decoder-test) on an Apple M1 Max
with 64 GiB of RAM, macOS 27.2.1 and CPython 3.12.8. Times are medians of
five rounds and peaks are median RSS from three fresh processes. The
[before](../benchmarks/results/decoder-memory-2026-12-18-before.json) and
[after](../benchmarks/results/decoder-memory-2026-12-18-after.json) reports
cover 11 inputs as both text and bytes. Both local builds identify as
0.1.0rc3. These results cover default synchronous decoding. Custom hooks
and async calls use a different path.

A separate [eight-library run](../benchmarks/results/decoder-memory-2026-12-18-libraries.json)
used the same local build and the [same library versions as the encoder](#encoder-memory-use).
It measured 10.90 ms and 49.9 MiB for the nested JSON records. The
[published rc3 wheel](../benchmarks/results/decoder-compact-2026-12-18-rc3.json)
measured 16.46 ms and 66.6 MiB on the same machine earlier that day.

For the JSON5 version of the records, cjson5 took 12.09 ms and peaked at
49.7 MiB. pyjson5 took 13.98 ms and peaked at 48.3 MiB.

To compare the saved local builds or the two eight-library runs, use

```sh
.venv/bin/python benchmarks/libraries.py --compare benchmarks/results/decoder-memory-2026-12-18-before.json benchmarks/results/decoder-memory-2026-12-18-after.json
.venv/bin/python benchmarks/libraries.py --compare benchmarks/results/decoder-compact-2026-12-18-libraries.json benchmarks/results/decoder-memory-2026-12-18-libraries.json
```

## Memory kept by the result

If you keep decoded data around, the size of the result matters as much as
the peak during parsing. For 100,000 one-element lists, the decoder now
returns **6.87 MiB of Python objects**, down from 9.16 MiB. That matches the
published rc3 wheel.

The earlier decoder optimization built lists by appending each item. Python
left spare slots for future items, even though the parser already knew how
many there were. We now allocate exactly that many slots. Lists remain
ordinary, mutable Python lists.

### What changed for UTF-8 input?

The two local columns isolate the list fix. The rc3 column shows the
published package before the other decoder improvements. Each figure
includes the outer list and all distinct objects reachable from it.

| Decoded data | PyPI rc3 | Before list fix | After list fix |
| --- | ---: | ---: | ---: |
| 100,000 one-element lists | 6.87 MiB | 9.16 MiB | 6.87 MiB |
| 100,000 three-element lists | 11.06 MiB | 11.83 MiB | 11.06 MiB |
| 10,000 nested records | 10.92 MiB | 7.19 MiB | 7.03 MiB |
| Same records written as JSON5 | 10.92 MiB | 7.19 MiB | 7.03 MiB |
| One value nested 100 levels deep | 6,428 B | 8,828 B | 6,428 B |

Repeated names and values account for much of the saving on records.
The [earlier string changes](#decoder-memory-use) let many records share
the same Python strings. The list fix saves another 0.16 MiB on this input.

| Input | Time before → after | Peak process memory before → after |
| --- | ---: | ---: |
| 100,000 one-element lists | 10.89 → 10.78 ms | 53.8 → 52.1 MiB |
| 100,000 three-element lists | 18.50 → 18.69 ms | 65.3 → 66.1 MiB |
| 10,000 nested records | 10.94 → 10.93 ms | 50.4 → 50.2 MiB |
| Same records written as JSON5 | 12.15 → 12.08 ms | 49.8 → 50.3 MiB |

The three-element lists illustrate why we measure both kinds of memory.
The result shrank by 6.5% even though peak RSS rose by 0.8 MiB. Timing
differences were small. Across all 12 inputs as text and bytes, no result
grew after the fix.

### Comparing libraries

The [README table](../README.md#speed-and-memory) uses the
[full eight-library run](../benchmarks/results/retained-2026-12-18-libraries.json)
and separate runs of the published rc3 wheel. The same 10,000 records take
1.21 MiB as compact UTF-8 bytes. Decoded into Python objects, they range
from 7.03 to 11.08 MiB depending on how much data the library shares.

We also read those records as JSON5 with comments and trailing commas.
cjson5 took 12.23 ms, peaked at 50.0 MiB and returned 7.03 MiB of objects.
pyjson5 took 14.10 ms, peaked at 48.7 MiB and returned 11.08 MiB.

We tested cjson5 0.1.0rc3 and the local development build alongside
Python 3.12.8’s `json`, MeteorJSON 3.13.0, orjson 3.13.0, ujson 6.1.0,
python-rapidjson 1.26, msgspec 0.23.0 and pyjson5 2.0.1.

### Repeat the measurement

We used an Apple M1 Max with 64 GiB of RAM, macOS 27.2.1 and CPython 3.12.8.
The tables show medians from five timing rounds and three independent memory
probes. See the [measurement method](#corpus-and-measurement-protocol) for
how shared objects count.

After [building the extension](#run-and-retain-a-baseline), run the same
12 inputs as text and bytes. For a shorter check, keep just the
`--case arrays` and `--case singletons` selections. Use a new output
directory for each build.

```sh
.venv/bin/python benchmarks/libraries.py --libraries cjson5 \
  --operation loads_str --operation loads_bytes \
  --case tiny --case numbers --case floats --case arrays --case objects \
  --case strings --case records --case long_string --case deep \
  --case json5_config --case json5_records --case singletons \
  --machine-id m1-max-64g --output /tmp/cjson5-benchmark/lists
```

The [before](../benchmarks/results/retained-2026-12-18-before.json) and
[after](../benchmarks/results/retained-2026-12-18-after.json) reports include
all 11 default decoder cases plus `singletons`. The local builds still report
version 0.1.0rc3. We verified the [published decoder](../benchmarks/results/retained-2026-12-18-rc3.json)
and [encoder](../benchmarks/results/retained-2026-12-18-rc3-encoder.json) runs
against the same PyPI wheel.

To see the change in bytes for every case, compare the saved reports.
The second command allows the change from an installed wheel to a checkout.

```sh
.venv/bin/python benchmarks/libraries.py --compare benchmarks/results/retained-2026-12-18-before.json benchmarks/results/retained-2026-12-18-after.json
.venv/bin/python benchmarks/libraries.py --compare benchmarks/results/retained-2026-12-18-rc3.json benchmarks/results/retained-2026-12-18-after.json --allow-context-change
```
