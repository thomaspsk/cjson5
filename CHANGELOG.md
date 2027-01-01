# Changelog

## 0.1.13 — PyPI stable release

- Fuse the default encoding path behind a size gate: builtin-shaped documents
  up to 64 nodes and 4,096 text characters render in one native pass; larger
  documents and walker rejections (cycles, depth past 512, non-builtin
  containers, non-string keys, overflowing ints, non-finite floats, unpaired
  surrogates) keep the unchanged two-stage builtin copy plus UTF-8 render, so
  large default encodes retain GIL release. Interleaved A/B against the 0.1.12
  build: default-path `dumps` medians track the untouched configured path
  within ±1 percentage point (parity within run-to-run variance). Output stays
  byte-identical (42/42 differential probe); the full test suite passes.
- Make the native encoder header self-contained (`<cstddef>`, `<cstring>`,
  `<type_traits>`) so builds no longer depend on include order, and widen
  astral strings by value instead of aliasing `Py_UCS4*` storage as
  `char32_t*`; add a GIL-release regression test through the default entry
  point.
- Refresh the complete eight-library README comparison from a 2026-12-31
  measurement of this candidate (macOS arm64, CPython 3.15.3).

The tagged build passed all 32 checks, including 25 tested portable wheels and
the sdist. Exact-artifact TestPyPI and PyPI promotion passed all five
architecture installation suites. All 26 files and approved README descriptions
match the manifest. Encoding output stays byte-identical to 0.1.12 (42/42
differential probe); error values, coordinates and messages are unchanged. See
[release evidence](docs/releasing.md#published-stable-release--0113).

## 0.1.12 — PyPI stable release

- Replace the pure-Python `_coordinates` error scan with C-level counting and
  searches. Malformed-body decode errors no longer pay a per-character Python
  loop: the measured 6.4 MiB `invalid` workload falls from 205.43 ms to
  6.55/6.65 ms medians (−96.8%, about 31×), reproduced across independent
  runs and retained in the benchmark reports. Error values, coordinates and
  messages are unchanged (157,336 exhaustive/randomized comparisons, zero
  mismatches; committed boundary tests guard the rewrite); valid-input
  throughput is unchanged within run-to-run variance.
- Refresh the complete eight-library README comparison from a 2026-12-30
  measurement of this candidate (macOS arm64, CPython 3.15.3).

The tagged build passed all 32 checks, including 25 tested portable wheels and
the sdist. Exact-artifact TestPyPI and PyPI promotion passed all five architecture
installation suites. All 26 files and approved README descriptions match the
manifest. Error values, coordinates and messages are unchanged (157,336
exhaustive/randomized comparisons, zero mismatches). See
[release evidence](docs/releasing.md#published-stable-release--0112).

## 0.1.11 — PyPI stable release

- Profile parsing, Python construction/cleanup, binary normalization and call
  overhead separately for ASCII, escaped, Unicode and tiny documents.
- Scan plain runs in escaped strings in bounded blocks, preserving scalar escape
  validation, diagnostics, surrogate handling and cancellation. Keep the
  existing unescaped wide-string path.
- Construct proven ASCII spans directly when both the source and all decoded
  string/key escapes are ASCII. Non-ASCII escapes retain checked constructors.
- Preserve 0.1.10 malformed-body fixes, hooks, async parity, integer precision
  and UTF-8/16/32 autodetection. No accepted-input or public API change.
- Refresh focused measurements and the complete eight-library README comparison.
- Refresh the universal development lock for docutils 0.23.2, markdown-it-py
  4.4.0 and pygments 2.21.1; use pyjson5 2.1.0 for the new reference baseline
  and Lychee 0.25.0 for Markdown maintenance. The
  [dependency audit](docs/dependency-audit-0.1.11.md) covers all 44 Python pins,
  seven CI action pins and the duplicate pyjson5 PRs #58/#59.

Local verification passed all 246 tests on CPython 3.15.3 and 3.11.5 and under
binding ASan/UBSan, fresh wheel/source installs and native fuzz/sanitizer checks.
All 36,176 differential observations are unchanged. See the
[measurements and verification evidence](docs/benchmarking.md#0111-decoding-strings).
The tagged build passed all 32 checks, including 25 tested portable wheels and
the sdist. Exact-artifact TestPyPI and PyPI promotion passed all five architecture
installation suites. All 26 files and approved README descriptions match the
manifest. Superseded dependency PRs #58/#59 are closed. See
[release evidence](docs/releasing.md#published-stable-release--0111).

## 0.1.10 — PyPI stable release

- Raise `JSON5DecodeError` for malformed UTF-8/16/32 input across sync/async
  decode and stream APIs, retaining the original `UnicodeDecodeError` as cause
  and reporting decoded diagnostic coordinates, including BOM/chunk boundaries.
- Reject unpaired surrogate escapes and raw surrogate code points in input
  strings/keys with `strict_json=True`, before hooks. Valid escaped pairs and
  default JSON5 surrogate behavior remain supported.
- Preserve callback/I/O exception identity and arbitrary-size integer precision.
  Callers previously catching codec errors for malformed bodies should catch
  `JSON5DecodeError` or `json.JSONDecodeError`; codec details remain in `__cause__`.

Local verification passed all 241 tests on CPython 3.15.3 and 3.11.5, fresh
wheel/source installs and native/binding ASan/UBSan. The README comparison uses
a fresh full eight-library report; focused checks measure the validation cost.
The tagged 25-wheel/sdist matrix and both five-architecture index installation
suites passed. All 26 files and README descriptions match the approved build.
See [release evidence](docs/releasing.md#published-stable-release--0110).

## 0.1.9 — PyPI stable release

- Profile parsing, Python object construction/cleanup and per-call overhead.
- Build proven unescaped ASCII strings directly without redundant Unicode
  width scans; escaped and non-ASCII input retain checked constructors.
- Consume each object member in one parser production while preserving trivia,
  EOF diagnostics, syntax-before-hooks, limits, ordering and cancellation.
- Add ASCII/fallback, callback reentry/GC/exception and object-production checks;
  retain matched measurements and refresh the full eight-library README table.

The tagged build passed all 32 checks, including all 25 tested portable wheels
and the sdist. Exact-file TestPyPI rehearsal and PyPI promotion passed all five
architecture installation suites. Both index file sets and README descriptions
match the approved manifest. See [release evidence](docs/releasing.md#published-stable-release--019).

## 0.1.8 — PyPI stable release

- Profile Unicode traversal, native rendering and Python result construction;
  avoid a complete UTF-8 round trip for eligible non-ASCII text results.
- Render into owned Latin-1/BMP/wider native units with checked growth and
  fused safe-field copying. Keep UTF-8 byte output and shared escape policies.
- Preserve callback ownership, reentry/error behavior, character limits and the
  single traversal; extend native width/boundary checks and installed Unicode tests.
- Copy CPython's Unicode-kind bit field before passing it by reference, preserving
  MSVC compatibility; refresh measurements after this portability fix.
- Retain [matched profiles and measurements](docs/benchmarking.md#018-unicode-encoding)
  and refresh the full eight-library README comparison for 0.1.8.

The tagged build passed all 32 checks, including all 25 tested portable wheels
and the sdist. Exact-file TestPyPI rehearsal and PyPI promotion passed all five
architecture installation suites. Both index file sets and README descriptions
match the approved manifest. See [release evidence](docs/releasing.md#published-stable-release--018).


## 0.1.7 — PyPI stable release

- Optimize compact native rendering after separately measuring traversal and
  rendering costs. Prove a conservative output bound once, and retain per-write
  accounting when limits or formatting require it.
- Fill initialized UTF-8 output storage directly and fuse safe ASCII validation
  with copying; escaped strings retain the shared spelling policy.
- Preserve owned native buffers, callback ordering/protection, exact Unicode and
  character-limit behavior, and the 0.1.6 single-traversal native-value path.
- Retain [baseline profiles and before/after measurements](docs/benchmarking.md#017-baseline-encoding),
  boundary/limit checks and a fresh full eight-library README comparison.

The tagged build passed all 32 checks, including all 25 tested portable wheels
and the sdist. Exact-file TestPyPI rehearsal and PyPI promotion passed all five
architecture installation suites. Both index file sets and README descriptions
match the approved manifest. See [release evidence](docs/releasing.md#published-stable-release--017).

## 0.1.6 — PyPI stable release

- Continue compact encoding at the first native value instead of discarding and
  repeating the supported prefix. Resolve conversion policy only when needed.
- Protect pending ancestors before callbacks while keeping ordinary descendants
  on the compact traversal; avoid the whole-graph conversion penalty.
- Preserve custom UUID attributes, timezone/dataclass/default callbacks, key
  ordering, shallow snapshots, cycle/depth guards and exception cleanup.
- Retain [mixed-graph measurements](docs/benchmarking.md#016-mixed-graph-encoding),
  safety regressions and a fresh full eight-library README comparison.
- Document uv metadata refresh for newly published package versions.

The tagged build passed all 32 checks, including all 25 tested portable wheels
and the sdist. Exact-file TestPyPI rehearsal and PyPI promotion passed all five
architecture installation suites. Both index file sets and README descriptions
match the approved manifest. See [release evidence](docs/releasing.md#published-stable-release--016).

## 0.1.5 — PyPI stable release

- Format synchronous datetime/date fields with a bounded decimal writer instead
  of stdio formatting, preserving minimum widths and timezone spelling.
- Export UUID integers through checked native bytes (CPython 3.14+) or public
  64-bit integer operations (older supported runtimes), then emit ASCII hex
  without an intermediate Python format string or UTF-32 buffer.
- Reuse the last exact immutable `datetime.timezone` offset within each call;
  custom timezone and UUID attribute callbacks retain per-value execution.
- Retain [native-type profiles and matched benchmarks](docs/benchmarking.md#015-native-type-encoding)
  for CPython 3.15 and the CPython 3.12 integer-export fallback.
- Refresh the full eight-library suite and generate the current README
  comparison from its 0.1.5 report. Local verification and maintenance CI reject
  stale versions, changed measured inputs and table drift; agent guidance and
  contribution/release checklists require the full README update.

The tagged build passed all 32 checks, including 25 tested portable wheels and
the sdist. Exact-artifact TestPyPI rehearsal and PyPI promotion passed all five
architecture installation suites; both index file sets and README descriptions
match the approved manifest. See [release evidence](docs/releasing.md#published-stable-release--015).

## 0.1.4 — PyPI stable release

- Keep plain synchronous graphs on the callback-free native traversal when
  `native_types` or `non_str_keys` is enabled but unused.
- Keep all ASCII fields in byte storage and scan/copy unescaped runs in bulk,
  avoiding UTF-32 expansion and UTF-8 conversion for long response strings.
- Retain [response benchmarks and profiling evidence](docs/benchmarking.md#014-response-encoding)
  with unchanged formatting, callbacks, limits and async behavior.
- Refresh the full eight-library suite and README for 0.1.4; keep historical
  reports with their measured versions. Synchronize the native GIL-isolation
  test's helper startup and give it a larger bounded execution window.

The tagged build passed all 32 checks, including all 25 portable wheels and
the sdist. TestPyPI rehearsal and exact-artifact PyPI promotion passed all five
architecture installation suites. See [release evidence](docs/releasing.md#published-stable-release--014).

## 0.1.3 — PyPI stable release

- Avoid a full native source copy when synchronously decoding unescaped Latin-1
  input. Preserve syntax, limits, duplicate order and caller-owned input; retain
  [large-object measurements](docs/performance.md#large-object-input-copying).
- Refresh the README and full eight-library benchmark suite for 0.1.3,
  retaining the measured source and `v0.1.3` release identity.

The tagged build, TestPyPI rehearsal and exact-artifact PyPI promotion passed,
including installation/semantic checks on all five target architectures.
All 25 wheels and the source archive are published. See
[release evidence](docs/releasing.md#published-stable-release--013).

## 0.1.2 — PyPI stable release

- Keep supported synchronous graphs on the compact native path when `default`
  is supplied, and traverse callback replacements with owned native state.
- Add opt-in datetime/date/UUID and dataclass conversion with `native_types`,
  plus `omit_microseconds` and `utc_z` timestamp formatting.
- Traverse normal synchronous dataclasses in the binding with per-call field
  definitions, add opt-in datetime/date/UUID dictionary keys via `non_str_keys`,
  and cover service-configured small calls with the native path.
- Use Latin-1/BMP/four-byte compact decoding with wider native retries from
  unchanged input; preserve strict syntax, diagnostics and hook ordering.
- Accelerate unescaped wide strings and repeated Unicode values, and select
  JSON5/strict-JSON grammar modes once per parse.
- Add `strict_json=True` across sync and async decoders for JSON-only inputs.
- Add `dumps_bytes` for direct UTF-8 bytes output with shared formatting/limits.
- Reduce default call overhead with native vectorcall entries, lazy decode
  policies and bounded tiny-work GIL retention; retain larger native GIL release.
- Add GIL-enabled CPython 3.15 to metadata, verification and the portable-wheel
  matrix; pin local development to Python 3.15.3. The complete tagged
  verification and 25-wheel matrix passed.
- Retain service benchmarks, refreshed eight-library measurements and local
  verification evidence for the combined preparation branch.

Existing defaults remain compatible. Native-type conversion takes precedence over
`default` only when explicitly enabled. The tagged build, TestPyPI rehearsal,
exact-artifact PyPI promotion and all five architecture installation suites
passed. All 25 wheels and the sdist are published on
[PyPI](https://pypi.org/project/cjson5/0.1.2/), with
[stable GitHub notes](https://github.com/thomaspsk/cjson5/releases/tag/v0.1.2).
The maintainer waived unavailable Codex review and the CAPTCHA-blocked visual
page check; metadata, hashes and installation checks passed.
See [release evidence](docs/releasing.md#release-evidence).

## 0.1.1 — PyPI stable release

First public stable release in the 0.1 series, retaining rc5's library
implementation, API, defaults and runtime dependencies.

- Include JSON5 1.0 decoding/encoding, synchronous streams, explicit asyncio APIs,
  type declarations and the Python-independent C++14 core described below.
- Fix every repository-file link in the packaged README to use an absolute
  GitHub URL, so documentation and benchmark links work on PyPI and TestPyPI.
- Require rendered README link checks in release preflight; the checkout-only
  link check cannot detect package-index relative-link failures.
- Retain fresh 0.1.1 development benchmarks before merging and rebuilding.

The full tagged build, TestPyPI rehearsal, exact-artifact PyPI promotion and all
five architecture installation suites passed on both indexes. The same 20 wheels
and source archive are published on [PyPI](https://pypi.org/project/cjson5/0.1.1/),
with [stable GitHub notes](https://github.com/thomaspsk/cjson5/releases/tag/v0.1.1).
The unpromoted 0.1.0 rehearsal remains immutable TestPyPI-only history.
See [release evidence](docs/releasing.md#release-evidence).

## 0.1.0 — TestPyPI rehearsal, not promoted

Prepared stable metadata with the public API, defaults and library implementation
validated in `0.1.0rc5`. Production promotion was stopped after TestPyPI browser
review found repository-relative README links returning 404. The immutable
`v0.1.0` tag and TestPyPI files remain historical rehearsal evidence.

- JSON5 1.0 decoding with Unicode keys, hooks, duplicate-key policies,
  character-based diagnostics and configurable resource limits.
- Encoding with JSON-compatible defaults, opt-in JSON5 formatting and
  synchronous stream APIs that preserve caller ownership.
- Explicit asyncio APIs with cooperative conversion, cancellable native workers,
  callback context preservation and stream backpressure.
- Type declarations and a Python-independent C++14 core; GIL-enabled CPython
  3.11–3.14 wheels target Linux glibc 2.28+ x86-64/arm64, macOS 11+ Intel/Apple
  silicon and Windows x64.
- Fresh pre-release benchmarks and stable-version documentation packaged with
  the release. Existing buffering, callback and runtime limits remain documented.

The tagged build passed on attempt 3 after two macOS runner-capacity failures.
TestPyPI publication and all 21 independently downloaded file hashes passed.
Production was never dispatched; the corrected first public stable release is
`0.1.1`. See [release evidence](docs/releasing.md#release-evidence).

## 0.1.0rc5 — PyPI prerelease

Fifth candidate, packaging the updated README and documentation. Library code,
public Python signatures, defaults, runtime dependencies and license terms
are unchanged from `0.1.0rc4`.

- Include the README's JSON5 configuration guidance and current eight-library
  speed/memory comparison.
- Align PyPI and TestPyPI installation examples with `0.1.0rc5`.
- Benchmark the rc5 development branch before release and use its measured
  results in the README and current benchmark documentation. Preserve published
  rc3/rc4 measurements as historical evidence.
- Require version, RC designation, install commands and current release docs to
  be updated and checked before tagging and building. Verify the packaged README
  before upload; record publication results separately afterward.

The immutable tagged build, TestPyPI rehearsal and PyPI promotion passed,
including binary-only installation/semantic checks on all five target
architectures. The same 20 wheels and source archive are published on
[PyPI](https://pypi.org/project/cjson5/0.1.0rc5/). The public project description
contains the updated rc5 README and benchmark table. See
[release evidence](docs/releasing.md#release-evidence).

## 0.1.0rc4 — PyPI prerelease

Fourth candidate, reducing encoder and decoder latency and memory use.
Public Python signatures, defaults, runtime dependencies and license terms
remain unchanged.

- Encode built-in values through compact native snapshots, batch string output
  and avoid intermediate Unicode copies for common synchronous output.
- Convert supported fixed-point floats directly, preserving negative zero and
  falling back to Python formatting for other values.
- Decode default synchronous inputs through compact parser storage and a narrow
  ASCII path. Reuse repeated short strings within each call.
- Allocate decoded lists to their exact final length, avoiding spare retained
  capacity while preserving mutable Python lists and safe partial cleanup.
- Add retained result-size measurements and verify benchmark wheel identity
  against the actual imported files. Document speed, peak memory and retained
  memory comparisons with published rc3 and seven reference libraries.

Measurements describe the documented Apple M1 Max host and individual workloads.
The final local comparison decoded 10,000 records in 10.93 ms versus published
rc3's 16.39 ms, with 50.2 versus 66.6 MiB peak process memory and 7.03 versus
10.92 MiB retained result size. See [benchmark tracking](docs/benchmarking.md#memory-kept-by-the-result)
for the reports, methodology and smaller regressions observed on some inputs.

The immutable tagged build, TestPyPI rehearsal and production installations
passed. The same 20 wheels and source archive are published on
[PyPI](https://pypi.org/project/cjson5/0.1.0rc4/). See
[release evidence](docs/releasing.md#release-evidence).

## 0.1.0rc3 — PyPI prerelease

Third candidate, with performance improvements and reproducible cross-library
benchmarks. Public Python signatures, defaults, runtime dependencies and license
terms remain unchanged.

- Copy common built-in encoder inputs directly into native storage and convert
  ordinary decoded dictionaries and numbers directly in the binding.
- Store parsed values in compact completion order and decode escapes in the
  owned input buffer, reducing per-value allocations and string copying.
- Preserve async hook order and cancellation while using the compact parser.
- Add versioned comparisons with seven JSON libraries, retained measurements,
  optional benchmark dependencies and reproducible latency/memory checks.
- Redact local metadata from shared reports and preserve the archived benchmark
  checksum across Windows checkouts.

The measured parser change reduced UTF-8 nested-record decoding from 29.12 to
15.38 ms and process peak RSS from 91.7 to 66.0 MiB on the documented M1 Max.
These observations are workload-specific. See [benchmark tracking](docs/benchmarking.md).

The immutable tagged build, TestPyPI rehearsal and production installations
passed. The same 20 wheels and source archive are published on
[PyPI](https://pypi.org/project/cjson5/0.1.0rc3/). See
[release evidence](docs/releasing.md#release-evidence).



## 0.1.0rc2 — PyPI prerelease

Second release candidate, incorporating the repository and release-readiness
work completed after the first TestPyPI rehearsal, plus resource-limit and
release-artifact hardening. Public signatures/defaults, platform targets, runtime
dependencies and license terms are unchanged.

- Stop oversized encoder graphs during snapshotting when their minimum output
  size already exceeds `max_size`; this can prevent later callbacks or other
  validation errors. Native rendering still checks exact output length.
- Check input lengths before copying, use base values for integer limits, stream
  write counts and separators, and validate async Unicode length access.
- Verify release provenance before download, use one immutable artifact ID for
  verification/publication, and reject unsafe or ambiguous archive members.
- Repair development verification on current pip by applying dedicated build
  constraints only to isolated source installations, with regression coverage
  for inherited settings.
- Unify runtime/platform tests, sanitizers, maintenance checks and portable wheel
  builds under one required **CI** check; retain manual publication and artifact
  provenance validation.
- Pin Actions to full commit SHAs, add weekly dependency-update PRs, and validate
  Markdown links and workflows automatically.
- Simplify the README, add bug/feature issue forms, remove obsolete Pipenv files,
  and separate current development guidance from historical milestone records.
- Include referenced workflow configuration and historical records in checked
  source distributions; refresh candidate status and release instructions.

The `rc1` tag no longer matches its saved build/manifest commit. Its recorded
TestPyPI rehearsal is historical evidence, not an rc2 release gate. The new
`v0.1.0rc2` tagged build, all 21 artifact hashes and all five TestPyPI architecture
installation checks passed. The exact 20 wheels and source archive are now
published on [PyPI](https://pypi.org/project/cjson5/0.1.0rc2/); see
[release evidence](docs/releasing.md#release-evidence).

## 0.1.0rc1 — TestPyPI rehearsal

First release candidate, published only to TestPyPI with all 20 wheels and the
sdist. Public rollout now targets `0.1.0rc2`. The tagged build, artifact hashes and
five architecture installation checks are recorded in
[release evidence](docs/releasing.md#release-evidence).

- JSON5 1.0 decoding, including Unicode keys, comments, trailing commas, escapes,
  hexadecimal numbers and nonfinite floats; UTF-8/16/32 binary inputs.
- Python values, numeric/object hooks, duplicate-key policies, character-based
  diagnostics and depth/size/integer limits.
- Encoding with JSON-compatible defaults and optional JSON5 keys, quotes and
  trailing commas; cycle detection, callbacks and synchronous file APIs.
- Asyncio decoding, encoding and stream APIs with cooperative conversion,
  cancellable native workers, callback context preservation and backpressure.
- Public type declarations, a Python-independent C++14 core, native sanitizer
  checks, and reproducible performance/memory observations.
- Portable wheel build and staged TestPyPI/PyPI publishing workflows, with
  complete-matrix validation and artifact provenance checks.

Initial wheel targets: GIL-enabled CPython 3.11–3.14; Linux glibc 2.28+ x86-64/arm64,
macOS 11+ Intel/Apple silicon, and Windows x64. Successful release builds and index
installations are required before claiming availability. See
[the rollout](docs/releasing.md) for outstanding release gates.
