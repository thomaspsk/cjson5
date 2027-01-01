# Performance measurements and limits

M4 tracks SAFE-04 and QA-01. Measurements describe a particular machine and
build, not a speed guarantee. Existing defaults and limits remain stable; 0.1.2
adds opt-in service APIs documented in [API semantics](api.md).

Released **0.1.13** (tag `v0.1.13`) fuses the default encoding path behind a size gate:
small builtin-shaped documents render in one native pass; larger documents keep
the unchanged two-stage builtin copy plus UTF-8 render, so large default encodes
retain GIL release. Output stays byte-identical. Interleaved A/B against the
0.1.12 build: default-path `dumps` medians track the untouched configured path
within ±1 percentage point (parity within run-to-run variance). See the
[current eight-library comparison](benchmarking.md#0113-candidate).

Released **0.1.12** (tag `v0.1.12`) replaces the pure-Python `_coordinates` error scan
with C-level counting and searches. The malformed-body decode median falls
from 205.43 ms to 6.55/6.65 ms (−96.8%, about 31×) on the measured workload; valid-input
throughput is unchanged within run-to-run variance. See the
[current eight-library comparison](benchmarking.md#0112-candidate).

Released **0.1.11** (tag `v0.1.11`) targets escaped-string decoding.
The [matched profiles and samples](benchmarking.md#0111-decoding-strings) show
about 34% less time for escaped Unicode bodies, 33% less with one late escape,
42% less for long escaped fields and 7% less for short ASCII escapes. Plain
ASCII, unescaped Unicode and tiny calls are effectively unchanged (about ±2%).
The largest measured cost was parsing: escaped Unicode owned parsing falls
from 267 to 125 µs, with construction/normalization largely unchanged. ASCII
escape proofs also remove redundant construction width scans. These local
CPython 3.15.3 measurements do not establish hs-utils throughput or speed on
other hosts. UTF-8/16/32 detection and 0.1.10 validation policies are retained;
encoder, `dumps_bytes`, unescaped Unicode and per-call costs remain follow-ups.
Dense-escape controls take about 3–7% more time; short-string controls remain
within 1–3%. The retained reports include both gains and these costs.
The [current full comparison](benchmarking.md#0111-candidate) refreshes every
README row. The tagged build and both five-architecture index installation
suites passed; see [release evidence](releasing.md#published-stable-release--0111).

Released **0.1.10** (tag `v0.1.10`) fixes
malformed-binary error classification and strict-mode surrogate rejection.
The [API contract](api.md#strict-json-decoding) records the compatibility policy;
the [fresh full comparison and policy-cost measurements](benchmarking.md#0110-candidate)
supply the candidate README. Strict Unicode checks add about 4% on the measured
Unicode body; tiny/ASCII/escaped medians change about 1–2%.
No new HTTP throughput gain is claimed. The latest hs-utils review reports
unchanged 0.1.9 endpoint throughput and no non-ASCII decoding gain; these external
results are kept separate from the historical local microbenchmarks.

Released **0.1.9** (tag `v0.1.9`) optimizes decoding. Publication and tagged
verification are recorded in [release evidence](releasing.md#published-stable-release--019).
See [parsing/construction/per-call measurements](benchmarking.md#019-decoding)
and the [full eight-library comparison](benchmarking.md#019-candidate).
Matched local bulk byte decoding takes 8–11% less time; the larger synthetic body
12% less and unique-field objects 13% less. Tiny calls and Unicode-heavy bodies
have little gain. These are serialization measurements on one host, not an
hs-utils HTTP rerun or a cross-platform speed guarantee.

Version **0.1.8** (tag `v0.1.8`) targets non-ASCII text encoding.
See the [phase profiles and matched Unicode results](benchmarking.md#018-unicode-encoding)
and [fresh eight-library comparison](benchmarking.md#018-candidate).

Version **0.1.7** (tag `v0.1.7`) optimizes baseline encoding after
separate traversal/rendering measurements. See the [profiles and matched results](benchmarking.md#017-baseline-encoding)
and [fresh eight-library comparison](benchmarking.md#017-candidate).

Version **0.1.6** (tag `v0.1.6`) targets the restart and
whole-graph conversion penalty. See the [mixed-graph results](benchmarking.md#016-mixed-graph-encoding)
and [fresh eight-library comparison](benchmarking.md#016-candidate).

Released **0.1.5** (tag `v0.1.5`) has matched
[native datetime/UUID benchmarks and profiles](benchmarking.md#015-native-type-encoding)
on CPython 3.15 and 3.12, plus a fresh full-suite comparison.

For a quick comparison across eight libraries, see the
[README](../README.md#speed-and-memory) and its
[0.1.12 candidate report](benchmarking.md#0112-candidate). The tagged build and
both five-architecture index installation suites passed; see
[release evidence](releasing.md#published-stable-release--0112).
Released **0.1.4** (tag `v0.1.4`) has a focused
[response-encoding comparison](benchmarking.md#014-response-encoding),
including the unused-option overhead fix and the measured ASCII bottleneck.
The [stable 0.1.2 results](benchmarking.md#stable-012-development-build) retain the
preceding release-preparation measurements: speed, peak memory during the call and the
size of the Python objects you keep afterward. Follow the
[pre-release benchmark procedure](benchmarking.md#benchmark-the-upcoming-release)
before merging release preparation, so the packaged docs describe that candidate.
The [published rc3/rc4](benchmarking.md#published-rc3-versus-rc4) and
[rc2/rc3](benchmarking.md#published-rc2-versus-rc3) comparisons remain as history.

The [benchmark guide](benchmarking.md) includes tested versions, earlier
experiments and instructions for repeating a comparison. The cjson5-only
measurements below use different inputs and timing methods. Compare results
within each experiment.

## Reproduction

Build an editable extension as in [verification](verification.md)
and confirm the facade and `_core` import from the checkout. Record the actual
extension build command and flags alongside each report; Python's sysconfig
flags alone cannot establish how a previously built extension was compiled.

```sh
.venv/bin/python benchmarks/suite.py --count 100000 --repeat 5 --warmup 1 --output /tmp/before.json
.venv/bin/python benchmarks/asyncio_phases.py --count 100000 --repeat 3 > /tmp/async-before.json
.venv/bin/python benchmarks/suite.py --case numbers --operation dumps --repeat 1 --profile /tmp/encode.prof --output /tmp/profile.json
.venv/bin/python -c 'import pstats; pstats.Stats("/tmp/encode.prof").strip_dirs().sort_stats("cumulative").print_stats(25)'
```

Apply the candidate, rebuild if native code changed, then run the same commands
with `after` filenames. Run benchmarks sequentially with other heavy work stopped;
do not run profiling, builds or tests alongside timing observations. Reports
include each sample, median end-to-end latency, characters/second, corpus version,
source SHA-256, source/output character counts, interpreter/compiler/OS/architecture,
build configuration/environment, import paths and Git state. `--compare` checks
compatible contexts and workloads and prints candidate/baseline latency ratios:

```sh
.venv/bin/python benchmarks/suite.py --compare /tmp/before.json /tmp/after.json
```

The generated corpus is version 1, defined in [suite.py](../benchmarks/suite.py);
no external corpus or reference implementation is vendored. It includes a tiny
JSON5 config, arrays of small arrays, wide objects, integer arrays, Unicode and
escaped strings, a long block comment, nesting up to the default 512 limit and an
unterminated comment. Comment lengths are 64 times `count`. Only decoding applies
to the invalid case; it measures rejection, not successful throughput. Tiny config
samples average 1,000 calls; other samples time one call. Each sample uses a fresh
subprocess with the configured number of discarded warmup calls. Validation and
size traversal happen after timing/RSS capture. cProfile is diagnostic and its
instrumented timings must not be used for speed comparisons.

## Memory and async phases

End-to-end RSS is process high-water RSS on macOS/Linux, normalized to bytes;
Windows reports null for this unavailable metric. It includes imports, workload
construction, warmup, intermediate representations and results. Peak growth
subtracts the post-import, pre-workload high water. Growth/character is not bytes
per allocation, a constant amplification factor or a total-memory limit.
`source_object_bytes` uses `sys.getsizeof`; `python_graph_bytes` sums shallow sizes
of unique objects in the workload's reference/input graph, excluding allocator
overhead. The generated reference graph remains alive during decoding, so these
RSS observations include it as well as the decoded result. Sharing and
interned/singleton objects affect the graph estimate.

The independent C++14 tool reports source/output capacities and native arena
capacity estimates without Python headers:

```sh
cmake -S . -B /tmp/cjson5-storage -DCMAKE_BUILD_TYPE=Release -DCJSON5_BUILD_BENCHMARKS=ON
cmake --build /tmp/cjson5-storage --config Release
/tmp/cjson5-storage/cjson5_storage 100000
```

On multi-configuration generators the executable is under `Release/`. Record
CMake's compiler and flags with the output. Arena accounting includes the
parsed document and its node vector capacity. Text and keys use offsets into the
owned input buffer, whose capacity is reported separately. Historical reports
also counted completion order, child lists and per-token string capacities,
including inline storage already present in object sizes. These are nominal
capacity estimates. Allocator metadata, parser stacks, transient reallocation
peaks and the encoder snapshot used to measure output are excluded. See the
[parser comparison](benchmarking.md#native-parser-storage) for process peaks.
The tool's deterministic workloads are related to, but not byte-identical to,
the Python suite; compare each tool only against itself.

[asyncio_phases.py](../benchmarks/asyncio_phases.py) measures source transfer,
native parse, Python materialization, Python snapshot, snapshot transfer, native
render and end-to-end operations independently with a 1 ms heartbeat. It records
monotonic process high-water RSS before/after each phase, not independent per-phase
memory peaks. Cancellation reports distinguish caller delivery from native worker
completion and flag operations that finished before cancellation. A separately
labelled callback deliberately sleeps for 5 ms to expose caller-code delays.
Preparation and other retained jobs count toward RSS; timings exclude preparation.
The harness calls private phase interfaces for diagnosis; they are not public APIs.

## Targets and input profiles

For this optimization, the selected target is at least 10% lower median
end-to-end encoding time on the fixed 100,000-integer and wide-object workloads
on the recorded host, plus lower median snapshot time,
without changing output, limits, hook behavior or cooperative work budgets. Check
the entire suite, RSS, phase heartbeats and cancellation for tradeoffs. A result
within run-to-run noise is inconclusive. These targets are review criteria for
this experiment and never ordinary unit-test timing assertions.

An initial profile for small untrusted configuration documents is
`max_size=65536, max_depth=32, max_int_digits=128, allow_duplicate_keys=False`.
Use the same options on decode and encode where applicable. This is an application
starting point, not a universal security or memory guarantee: size caps constrain
input/output units, and callbacks, Python graph snapshots, key sorting and single
scalar conversions can still dominate memory or latency. Choose tighter values
when an application's legitimate documents allow them. The raw dense-array
measurements below explain why multi-megabyte caps need explicit memory planning.

Measure a dense input at this profile's size boundary with
`python benchmarks/suite.py --case bounded --count 32767 --repeat 5 --output /tmp/bounded.json`.
This uses 32,767 zeros in a 65,535-character array, the profile options above and
compact separators for encoding. Larger counts are clamped to this workload size;
it is a size-boundary probe, not a representative config or a worst-case proof.

## Broader platform validation

M4 proposes Linux arm64 separately from the existing Linux x86-64, macOS arm64
and Windows CI jobs. The `ubuntu-24.04-arm` jobs exercise GIL-enabled CPython
3.11–3.15, isolated sdist/wheel builds, fresh installations of both, the full
semantic/async suite and the independent C++14 core. The PR checks are the source
of remote validation evidence. A configured job alone does not establish support.
No PyPy, free-threaded, subinterpreter, abi3 or other runtime support is added.

## M4 observations

Observed on 2026-12-14: Apple M1 Max, 64 GiB RAM, macOS 27.2.1 arm64,
GIL-enabled CPython 3.12.8, Apple clang 21.0.0, setuptools extension using
`-O3 -DNDEBUG -g -std=c++14 -Wall -Wextra` (plus Python's platform flags).
The existing M3 extension is identical for both runs; only Python snapshot cap
selection changes. The native storage tool uses CMake Release
`-O3 -DNDEBUG -std=c++14`.

Baseline is merged M3 commit `8d6df2929f595047decfcfe8a92913e8a96d8af9`.
To reproduce the baseline on another checkout, copy the benchmark tools from this
PR into that checkout, build/install it, then run the commands above. The
candidate is this PR's `_encoder.py` change. Both reports identify the baseline
Git HEAD plus a dirty worktree; the optimization had not yet been committed.
The CPU query was unavailable inside the benchmark sandbox; the model and RAM
above were read separately with `sysctl`.

The archived reports retain the original samples. Local paths and working
tree filenames were removed. Python configure arguments and nonempty build
environment values were replaced with SHA-256 digests. Compare the two
redacted reports together to preserve the build context check.

See the [sync before](../benchmarks/results/m4-before.json),
[sync after](../benchmarks/results/m4-after.json),
[async before](../benchmarks/results/m4-async-before.json),
[async after](../benchmarks/results/m4-async-after.json),
[bounded input profile](../benchmarks/results/m4-bounded.json),
[native storage](../benchmarks/results/m4-storage.jsonl).
Sync: five fresh processes per operation/workload, one discarded warmup per
process, count 100,000. Async: three fresh processes, no warmup, count 100,000.
The sync and async harnesses ran sequentially, without concurrent builds/tests.

| Encode workload | Baseline median (s) | Candidate median (s) | Candidate/baseline |
| --- | ---: | ---: | ---: |
| Tiny config (per call, 1,000-call samples) | 0.00001154 | 0.00001093 | 0.947 |
| Arrays of small arrays | 0.67907 | 0.63225 | 0.931 |
| Wide object | 0.23910 | 0.18871 | 0.789 |
| Integer array | 0.19056 | 0.14992 | 0.787 |
| Unicode strings | 0.12573 | 0.12610 | 1.003 |
| Depth 512 | 0.0007163 | 0.0007045 | 0.984 |

The two targeted sync workloads improved by about 21% in these runs. Decode
medians stayed within 2.2% of baseline across this suite; string encoding was
within 0.3%. These are observations, not general speed claims. cProfile on the
100,000-integer encode identified 100,000 calls to `number` and `sorted`, plus
100,000 sorting-key lambda calls. The candidate removes those 200,000 sorting
and key calls. Profiling timings are excluded from the comparison.

| Async phase | Baseline median (s) | Candidate median (s) | Largest gap before/after (ms) |
| --- | ---: | ---: | ---: |
| Source transfer | 0.00216 | 0.00212 | 1.662 / 1.558 |
| Native parse | 0.01556 | 0.01563 | 1.610 / 1.532 |
| Python materialization | 0.19801 | 0.19715 | 2.266 / 2.294 |
| Python object snapshot | 0.31586 | 0.27612 | 10.675 / 11.751 |
| Snapshot transfer | 0.23303 | 0.23064 | 2.991 / 3.009 |
| Native render | 0.02553 | 0.02545 | 1.274 / 1.328 |
| End-to-end aloads | 0.21290 | 0.21172 | 2.242 / 2.165 |
| End-to-end adumps | 0.60669 | 0.56636 | 21.038 / 21.118 |
| Long comment parse | 0.00880 | 0.00877 | 1.215 / 1.324 |

Async snapshot time fell about 13%, and adumps about 7%. Maximum gaps did not
improve: unchanged batching, allocation, hashing and cleanup still matter. All
large phases show independent heartbeat progress in every run. The deliberately
blocking 5 ms callback produced no heartbeat ticks during its short operation,
with observed gaps of 5.33–7.84 ms across before/after runs.
Native parse/render cancellation occurred before completion in all samples.
Candidate median caller/worker-stop latencies were 0.036/0.374 ms for parsing and
0.041/0.219 ms for rendering; baseline was 0.036/0.359 ms and 0.035/0.204 ms.
Snapshot cancellation delivery medians were 0.079 ms before and 0.084 ms after.
No tighter cancellation or heartbeat guarantee follows from these observations.

Candidate sync process peaks were 69.7–73.7 MB for decoding integer arrays and
87.0–88.2 MB for encoding them. Wide-object encoding peaked at 124.5–126.8 MB;
Unicode-string encoding at 126.5–130.4 MB. Async combined-workload peaks were
297.5–300.5 MB, versus 298.3–299.2 MB before. There is no demonstrated RSS
improvement. Output/source size alone is an inadequate total-memory budget.

Native-only capacity accounting for 100,000 integers: 588,891 input characters,
2.62 MB source capacity, 20.58 MB arena estimate and 5.24 MB output capacity
coexist. Each Node occupies 112 bytes before variable storage. A wide object
uses a 28.77 MB arena estimate; 100,000 short Unicode strings use 20.78 MB.
The long-comment source is 6,400,005 characters and has 51.20 MB capacity while
its one-node arena estimate is only 196 bytes. These distinctions motivate the
small initial configuration cap above; they do not establish an allocation bound.
The 65,535-character dense bounded-profile probe decoded in a median 0.0165 s
with 36.4–40.6 MB process peaks and encoded in 0.0451 s with 43.6–44.3 MB peaks
(same five-process, one-warmup method). Even this small input can need tens of
megabytes including the interpreter, source, reference graph and conversion.

Local validation: checkout facade/extension import confirmed; root unittest
discovery passes 76 tests. New SAFE-03 coverage checks project/interpreter cap
precedence and ties, positive/negative values and keys, exact boundaries,
disabled interpreter caps, huge project caps, and callback changes during both
sync and async encoding. Existing round trips, hook/error/cleanup, concurrency,
responsiveness and cancellation checks remain passing. CMake/CTest passes the
independent core and builds/runs storage accounting; native ASan/UBSan passes
40,000 parser and 20,000 renderer seeded fuzz/mutation cases. Isolated sdist/wheel
builds, archive checks and fresh wheel/source installs pass all 66 semantic tests
per artifact. No timing thresholds are added to ordinary tests, and no public
signatures, defaults, conversion policies or native ownership rules change.

## Service response workloads

Fresh 0.1.2 measurements on CPython 3.15.3 are retained in the
[current service report](../benchmarks/results/service-0.1.2-followup-python315.json)
and [release benchmark guide](benchmarking.md#stable-012-development-build).
The matched-Python 3.12.8 before/after comparison below remains historical;
its measurements are not relabelled as a new version or Python runtime.

The service-facing change targets an unused `default` hook forcing Python graph
snapshotting, per-value datetime/UUID callbacks, JSON-only request validation,
small-call overhead, ASCII string scanning and direct bytes output. New behavior
is opt-in through [API options](api.md): `native_types`, `omit_microseconds`,
`utc_z`, `strict_json`, and `dumps_bytes`. Existing defaults remain compatible.
Basic non-string dictionary keys retain their existing conversions.

Reproduce the synthetic workload with:

```sh
.venv/bin/python benchmarks/service.py --output /tmp/cjson5-service.json
```

The [before report](../benchmarks/results/service-before.json) uses source commit
`092983f76255a26ac2d3a513be0284d8558bb071` built in a separate checkout. The
[after report](../benchmarks/results/service-after.json) uses the implementation
in this change. Both record source and harness SHA-256 hashes. Measurements ran
on the same macOS arm64 host with CPython 3.12.8, normal optimized extension
builds, calibrated loops, five samples and alternating case order. Each report
contains raw samples; table values are medians in microseconds. The synthetic
100-entity response is 84,601 characters of compact JSON and includes date,
datetime and UUID values. Native conversion and bytes cases assert byte-identical
output against the same compact JSON document. Decode bytes are pre-encoded
outside the timed region. Payload creation, imports and calibration are excluded.

| Operation | Before µs | After µs |
| --- | ---: | ---: |
| Small encode, default options | 4.43 | 0.88 |
| Small decode, default options | 3.32 | 1.38 |
| Plain page encode, no hook | 256.32 | 256.97 |
| Plain page encode, unused default hook | 1563.79 | 257.36 |
| Page encode, default hook converts common types | 2113.76 | 649.77 |
| Same page, native_types=True | — | 394.93 |
| Same page, native_types=True, bytes output | — | 386.66 |
| Page decode, str | 216.77 | 115.33 |
| Page decode, bytes | 218.25 | 120.75 |
| Page decode, strict_json=True | — | 112.80 |

The unused-hook penalty disappears on this workload. Keeping the existing hook
is about 3.3× faster; opting into native types is about 5.4× faster than the old
hook path. This does not establish parity with meteorjson. The real hs-utils
application, aiohttp routing, client load, throughput and p99 latency were not
rerun here. The separate runs can include host noise and are not HTTP service
capacity measurements. Peak and retained memory were not measured in this run.

Converted graphs with sorting, key skipping, duplicate rejection or explicit
size/digit limits still use the shared Python snapshot where needed. Async calls
retain cooperative traversal and do not use the synchronous callback traversal.
Dataclasses use shallow Python field inspection; custom tzinfo methods and user
default callbacks can still execute Python. The decoder string optimization
primarily benefits ASCII documents without backslashes; it does not establish a
speedup for every Unicode/escaped-input profile.

For a service integration, configure syntax separately from response formatting:

```python
request_value = cjson5.loads(body, strict_json=True)
response_body = cjson5.dumps_bytes(
    response_value, native_types=True, omit_microseconds=True, utc_z=True,
    ensure_ascii=False, separators=(',', ':'), allow_nan=False,
)
```

Select timestamp options to match the application's wire contract. With native
conversion disabled, the existing `default` callback remains the customization
point. With it enabled, native conversions take precedence for those values.

## Remaining service findings follow-up

The initial PR only partly covered dataclasses, configured small calls, extended
non-string keys and escaped decoding. The follow-up implements native sync
field traversal with shared per-call metadata snapshots, `non_str_keys=True`,
a validated common-options path, and narrow ASCII escapes with Unicode retry.
See the [same-Python comparison](benchmarking.md#follow-up-service-comparison)
and current release report for measured results. Strict JSON and direct bytes
output were already implemented in the initial pass.

General UTF-8 decoding and call overhead still leave room for optimization; the
reported gains do not establish universal parity with reference libraries.
The original hs-utils aiohttp benchmark remains unavailable/private, so HTTP
throughput/p99 claims remain unverified.

## Large object input copying

Default synchronous decoding now borrows immutable, unescaped Latin-1 input
during both parsing and Python conversion. Previously it copied the entire source
into native storage and freed that copy before conversion. Escaped input retains
owned storage for in-place unescaping; custom policies, wider input and async
ownership rules retain their existing paths. Public options, syntax, insertion
order, limits and result sizes are unchanged (SAFE-01/04, DEC-01/04/08).

The measured version is **0.1.3**, now released as tag `v0.1.3`. On macOS arm64,
GIL-enabled CPython 3.15.3 and Apple Clang 21, the one-million-key object used
4.9–5.1% less median peak RSS than the original 0.1.2 baseline.
These fresh-process measurements include input construction and the result;
they are not total-memory budgets or bounds for other documents.

| Object members / input | Median time 0.1.2 → 0.1.3 (ms) | Median peak RSS 0.1.2 → 0.1.3 (MiB) |
| --- | ---: | ---: |
| 100,000 / str | 17.38 → 14.11 | 67.61 → 66.55 |
| 100,000 / bytes | 17.37 → 14.13 | 67.48 → 66.61 |
| 1,000,000 / str | 271.28 → 210.75 | 373.91 → 355.73 |
| 1,000,000 / bytes | 277.83 → 212.16 | 374.97 → 355.70 |

Baseline commit: `8e2c7df160652fc64c054d7ac5359cf982fb185b` (0.1.2).
0.1.3 candidate commit: `0ce22f8cc052ea76db4f1099b9fca83494f0ce8b`. Both use optimized
builds via `.venv/bin/python setup.py build_ext --force --inplace`. The scanner
also uses a pointer/length view on owned paths. All 22 cjson5 decode rows in the
full 0.1.3 report have compatible workload fingerprints and unchanged retained
result sizes against the baseline. Runs were sequential, not interleaved;
timing differences can include host drift. These results do not establish a
uniform memory reduction, an encoding improvement or broader platform behavior.

The [original baseline](../benchmarks/results/decoder-input-2026-12-19-before.json)
and [million-key baseline](../benchmarks/results/decoder-input-million-2026-12-19-before.json)
retain their actual 0.1.2 metadata. The fresh [0.1.3 full suite](../benchmarks/results/v0.1.3-2026-12-19.json)
and [0.1.3 million-key report](../benchmarks/results/v0.1.3-million-2026-12-19.json)
identify the measured package as 0.1.3, with five timing samples and three memory
probes per row. [Candidate build commands](../benchmarks/results/v0.1.3-2026-12-19-build.txt)
and the [baseline build log](../benchmarks/results/decoder-input-2026-12-19-before-build.txt)
are retained after path redaction. Earlier investigation reports remain historical;
their package versions have not been relabelled. No builds/tests overlapped timing.
To repeat the candidate after building it:

```sh
.venv/bin/python benchmarks/libraries.py --label v0.1.3 --build-log /tmp/build.txt --output /tmp/v0.1.3
.venv/bin/python benchmarks/libraries.py --libraries cjson5 --case objects --count 1000000 --operation loads_str --operation loads_bytes --repeat 5 --memory-repeat 3 --label v0.1.3-million --build-log /tmp/build.txt --output /tmp/v0.1.3-million
```

Local validation passed the shared verifier: 180 root-discovered tests, three
native checks, archive validation and fresh wheel/source semantic tests. Native
parser and encoder ASan/UBSan checks passed, including 80,000 parser seeded
JSON5/JSON fuzz/mutation cases. A disposable instrumented binding passed all 127
library/bootstrap tests, including async cleanup and surviving-worker checks.
Benchmark tooling ran under the normal verifier; its nested macOS Python
processes lose the ASan preload. Other platforms/runtimes remain remote checks.

## Unicode and synchronous call overhead

The [current matched comparison](benchmarking.md#unicode-and-call-overhead-comparison)
uses the same frozen harness/interpreter on a fresh original-PR control and the
candidate. It reports every workload, including unique short Unicode collections
and escaped-input limits. The implementation uses width-aware compact storage,
vectorizable unescaped wide-string scans, bounded Unicode value-cache probing,
lazy default decode policies and smaller native call entries. Tiny native work
can retain the GIL within documented implementation bounds; larger/general work
and async workers retain their existing release behavior. The HTTP harness remains
unavailable, so these results support serialization claims only.
