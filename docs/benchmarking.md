# Comparing library performance over time

[benchmarks/libraries.py](../benchmarks/libraries.py) compares cjson5 with stdlib
`json`, MeteorJSON, orjson, UltraJSON, python-rapidjson, msgspec and pyjson5.
It tracks SAFE-04 and QA-01 without changing the public API, runtime dependencies
or ordinary test timing requirements. The existing [performance suite](performance.md)
owns the separate cjson5-only optimization, native storage and async experiments.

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
directory and command redirection. RSS is unavailable there and recorded as null.
Portable tooling does not establish new platform evidence.

The full run defaults to count 100,000, five timing samples per row, 50 ms target
batches and three independent memory probes. The initial run took about 8.5 minutes.
Stop other heavy work; do not overlap measurements with builds, tests or profiling.
Each run requires a new or empty directory and writes:

- `results.json`: actual versions, Git commit/status, host/Python/compiler/build
  environment, imports, extension/runner hashes, optional embedded build log,
  workload/output hashes and lengths, all timing/RSS samples and capability probes.
- `summary.csv`: library versions, cjson5 version/commit, source/output sizes,
  min/median/max latency and median process peaks for tracking or plotting history.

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

Repeat `--case` or `--operation` to select workloads. `--memory-repeat 0` skips RSS.
Missing requested references fail with a hint; unselected packages are never
required. Smoke results validate the tool, not development speed.

## Compare a candidate

To compare published wheels, create two fresh environments with the same Python
interpreter. Install each candidate and the pinned references directly from PyPI,
retaining pip's installation report. For example, from the repository root:

```sh
.venv/bin/python -m venv /tmp/cjson5-rc2
.venv/bin/python -m venv /tmp/cjson5-rc3
/tmp/cjson5-rc2/bin/python -m pip install --index-url https://pypi.org/simple --only-binary=:all: --no-cache-dir --report /tmp/rc2-install.json cjson5==0.1.0rc2 -r requirements/benchmarks.txt
/tmp/cjson5-rc3/bin/python -m pip install --index-url https://pypi.org/simple --only-binary=:all: --no-cache-dir --report /tmp/rc3-install.json cjson5==0.1.0rc3 -r requirements/benchmarks.txt
/tmp/cjson5-rc2/bin/python benchmarks/libraries.py --installed-package --installation-report /tmp/rc2-install.json --machine-id m1-max-64g --label pypi-rc2 --output /tmp/pypi-rc2-results
/tmp/cjson5-rc3/bin/python benchmarks/libraries.py --installed-package --installation-report /tmp/rc3-install.json --machine-id m1-max-64g --label pypi-rc3 --output /tmp/pypi-rc3-results
```

Run sequentially with heavy work stopped. Installed mode checks the facade and
extension belong to the same non-editable distribution. The optional installation
report must match the imported version and identify a wheel. Its filename and
SHA-256 are retained without local download paths or URL credentials. The report's
Git commit identifies the benchmark checkout, while the package version and wheel
hash identify the measured library. Local compiler metadata describes the host,
not the wheel's original build. Source and installed modes are distinct comparison
contexts. The measured corpus and protocol are identical.

After a change, rebuild and rerun using the same references, selections and settings:

```sh
.venv/bin/python setup.py build_ext --inplace --force > /tmp/cjson5-benchmark/build-after.txt 2>&1
.venv/bin/python benchmarks/libraries.py --machine-id m1-max-64g --label after --build-log /tmp/cjson5-benchmark/build-after.txt --output /tmp/cjson5-benchmark/after
.venv/bin/python benchmarks/libraries.py --compare /tmp/cjson5-benchmark/before/results.json /tmp/cjson5-benchmark/after/results.json --comparison-output /tmp/cjson5-benchmark/comparison.json
```

Candidate/baseline latency below 1 means improvement; above 1 means slowdown.
JSON output includes every library, both package versions/commits, output changes
and process peaks; terminal output focuses on cjson5. Different source hashes,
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
