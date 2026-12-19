# 0.1.2 preparation and release validation

The requested draft PR combines all local library, documentation, benchmark and
Python 3.15 changes on `codex/prepare-0.1.2`, targeting `main`. Package version
is 0.1.2 (stable), not an RC. The original draft request did not authorize
tagging/publication. The maintainer subsequently authorized both; the tagged
build, TestPyPI rehearsal and exact-artifact PyPI promotion passed. See the
[published acceptance record](releasing.md#published-stable-release--012) for
actual run/artifact identities, platform coverage and explicit review/visual-check
waivers. The preparation records below retain their original scope and identities.

## Earlier service-change evidence

Before the additional Python 3.15 work and version update, macOS arm64 CPython
3.12.8 validation passed 161 Python tests, the full shared verifier (including
fresh wheel/source installations), native and binding ASan/UBSan, and 80,000
seeded JSON5/strict-JSON parser cases. LeakSanitizer was disabled for the host
Python, as documented in verification.md. These results do not establish a
Python 3.15 or cross-platform pass.

The retained [before](../benchmarks/results/service-before.json) and
[after](../benchmarks/results/service-after.json) reports record the actual
CPython 3.12 environment and source/harness hashes. They are not relabelled as
0.1.2 measurements. The real hs-utils aiohttp throughput/p99 harness was not rerun.

## Initial combined 0.1.2 preparation

The initial clean measurement commit is
`f154623c572fd3b912a11bcf3ef6d9549eb4e413`. The initial report/docs commits retained those inputs. The follow-up below
changes library inputs and requires its own verification and measurements.

| Check | Observed result |
| --- | --- |
| Host | macOS 27.2.1 arm64, Apple M1 Max, 64 GiB RAM; GIL-enabled CPython 3.15.3. |
| `.venv/bin/python tools/verify.py` before benchmarks | Passed: 162 root Python tests, three CMake/CTest checks, archive/typing/license and strict metadata checks, fresh wheel/source installations and semantic/async/service-option tests. Facade and `_core` imports identify this checkout. |
| Initial sandboxed verifier | Root/native/wheel checks passed, but fresh sdist build dependencies could not resolve the index. The complete rerun with network access passed; the failed attempt is not counted as a full pass. |
| Workflow review | The only workflow change adds CPython 3.15 to the existing bounded matrix. Permissions, SHA pins, timeouts, runner types and concurrency limits are unchanged. No untrusted CI runs were approved. |
| `actionlint -color` | Passed with the locally installed actionlint binary. |
| Offline Markdown/fragment check | Passed with Lychee using the documented repository URL remap. 396 links checked: 316 OK, 80 excluded, zero errors. |
| Benchmark validation | The full pinned eight-library suite uses five timing rounds and three independent memory probes per row. Current results/build hashes are retained in the [benchmark guide](benchmarking.md#stable-012-development-build). |
| Service benchmark | The new 0.1.2 report identifies package version, measured commit, source/harness hashes and the exact native extension/build-log digests. It is a synthetic serialization workload, not hs-utils HTTP throughput. |

The earlier native/binding sanitizer evidence above used CPython 3.12.8 and the
same library sources. The combined CPython 3.15 preparation does not claim a new
binding sanitizer run on 3.15. Tagged release builds, all 25 portable wheels,
other runtime/platform results, TestPyPI rehearsal and PyPI promotion remain
pending. Local verification cannot stand in for those results.


## Initial archive and log identity

The final shared verifier passed again after the candidate reports and README
were updated: 162 root tests, three native checks, strict archive/metadata checks
and both fresh install suites, including service options. The initial sdist README and
PKG-INFO and wheel METADATA descriptions match the approved README. Those initial archives used the measured inputs. The follow-up below is a
separate measured/verified revision.

These are host-local verification archives, not a portable release manifest or
published files. Later commits only record results/evidence; the sdist itself
cannot contain its own digest.

| Local archive | SHA-256 |
| --- | --- |
| `cjson5-0.1.2-cp315-cp315-macosx_27_0_arm64.whl` | `e3828f6a8c8e18fcd35fa76ce09436fd15590be28e8961230100c84616015b2c` |
| `cjson5-0.1.2.tar.gz` | `fa879245dcf41eab9df6cefb2d584d24323d413d03926b9a4ddf5df7a0694e9b` |

Raw logs remain outside the repository because they contain checkout/build paths.
These original log digests identify the observed runs:

| Log | SHA-256 |
| --- | --- |
| `cjson5-0.1.2-prebenchmark-verify.log` | `02bb90e7b7aad698b63e19a8347abffae1c9567945e5db372aa0b2c083541c09` |
| `cjson5-0.1.2-final-verify.log` | `35bae112c9b826c2e85c62c01a3faaccf72fbc7ab39b9c961d317d8396a4c08a` |
| `cjson5-binding-asan.log` | `04703c02164316686f8e3507fdfcb0f16f0c5479afb7b3d3c5fe8d112bbdf87c` |
| `cjson5-binding-service-asan.log` | `29324c781b1966f13fbb8bf7114d1260da8b2874c6b1ba234ffbd2120eb14ce2` |

## Follow-up on the original service findings

The first pass left partial coverage for native dataclasses, service-configured
small calls, extended non-string keys and escaped ASCII decoding. This follow-up
adds direct field traversal and per-call metadata snapshots, `non_str_keys=True`,
a fully validated common-options path and narrow ASCII escape decoding with
Unicode retry. New tests cover descriptors/reentry/cleanup, inherited slots and
pseudo-fields, field cache isolation, coroutine-marked hooks, extended keys,
collisions, mutable parents, strict errors and sync/async parity.

The real hs-utils benchmark repository is private and unavailable, as confirmed
by the maintainer. Its aiohttp throughput/p99 results cannot be rerun here.
The clean follow-up source is `61e25cccc8a9dc4c18cb65c83cd73326836bb154`.
Same-runtime synthetic measurements are retained in the
[before](../benchmarks/results/service-gaps-0.1.2-before.json) and
[after](../benchmarks/results/service-gaps-0.1.2-after.json) reports; their harness
SHA-256 hashes match. The refreshed [368-row release report](../benchmarks/results/development-0.1.2-service-gaps-2026-12-18.json)
contains five timing samples and three memory probes per row. Sources, native
binary, harness and actual build-log hashes identify the observed build.

| Follow-up check | Result |
| --- | --- |
| Root discovery | 171 tests passed on macOS arm64 CPython 3.15.3. |
| Shared pre-benchmark verifier | Passed native/semantic/async checks, archive/metadata checks and fresh wheel/source installs including the new service-gap module. |
| Native ASan/UBSan | Parser/encoder checks and 80,000 JSON5/strict-JSON fuzz/mutation cases passed for the final native source. |
| Binding ASan/UBSan | All 171 tests passed on an instrumented CPython 3.15.3 binding in a disposable checkout. LeakSanitizer was disabled for the host Python. A sitecustomize in the disposable environment re-exported the macOS ASan runtime for nested Python processes. |
| Workflow/link checks | Actionlint passed; final offline local links/fragments pass. |

Final packaging verification after the refreshed reports passed: 171 root tests,
three native checks, strict metadata/archive checks, and both fresh install
suites including service options/gaps. All 368 release rows compare against the
initial 0.1.2 run with unchanged output hashes. The packaged README/PKG-INFO and
wheel METADATA descriptions match the approved README.
The original reports retain their measured commits and are not relabelled. The initial report
and archive identities above remain historical; they are not relabelled.


### Follow-up sanitizer log identity

| Log | SHA-256 |
| --- | --- |
| `cjson5-gaps-binding-asan-final.log` | `d0b4070e8224ac2c9d33052a2fb7706682ed0d6e960deb72dbd462360575865a` |
| `cjson5-gaps-native-asan-final.log` | `22b1b7c0f9a42eadbf93f5ab3908d5612ae40ac4c2790bc31dfbe1854bd86f6a` |

### Follow-up local archives

These are host-local verification builds; portable wheels and publication are pending.

| Archive | SHA-256 |
| --- | --- |
| `cjson5-0.1.2-cp315-cp315-macosx_27_0_arm64.whl` | `7ec67aab5611566f3ec660586fbd5b065b5cf29f8c26555062b3ab320a0a597c` |
| `cjson5-0.1.2.tar.gz` | `1275c8d8fec00ddae0c50605c301059c6feda35e1e97204bbcd9001d390319aa` |

Final shared-verifier log SHA-256: `07140664b28b1daf12729b650da0f4d6214adda93a51831b7f8ead252b8aa5c4`.

## Review

Codex assisted implementation, tests, benchmarks, documentation and PR preparation.
Local self-review is not independent human approval. The maintainer reviews and
merges; publication is a separate task.

## Unicode and call-overhead follow-up

The final measured library/harness source is `ca327d977cdd6dc9d821440ede29c058f54b420f`.
This follow-up adds width-aware compact decoding, vectorizable unescaped wide-string
scans, per-parse grammar-mode specialization, bounded repeated-value caching,
native default argument entries, lazy decode
policy creation and bounded tiny-work GIL retention. Public signatures/defaults
remain unchanged. Async worker/context/cancellation behavior is unchanged.

The [current full report](../benchmarks/results/development-0.1.2-unicode-calls-2026-12-18.json)
retains 368 rows, five timing samples and three independent memory probes per row.
All workload/output fingerprints match the preceding service follow-up. The frozen
[Unicode/call harness](../benchmarks/unicode_calls.py) uses a fresh isolated rebuild
of original PR head `ea60648` for its [control](../benchmarks/results/unicode-calls-0.1.2-before.json)
and the final source for its [candidate](../benchmarks/results/unicode-calls-0.1.2-after.json).
The same interpreter and harness hash are recorded. Cases alternate order across
five rounds, but backend runs were sequential. timeit disables cyclic GC during
these matched timings; this differs from the full library protocol. Inputs and
outputs are validated. The [refreshed service report](../benchmarks/results/service-0.1.2-unicode-calls.json)
also records this source/build.

The [comparison](benchmarking.md#unicode-and-call-overhead-comparison) retains every
case and sample, including remaining unique/escaped-input limits; no universal
Unicode speedup or MeteorJSON parity is claimed. The real hs-utils HTTP harness
remains private/unavailable, so HTTP throughput/p99 gains cannot be established.

| Check | Observed result |
| --- | --- |
| Host/runtime | macOS 27.2.1 arm64, Apple M1 Max, 64 GiB RAM, GIL-enabled CPython 3.15.3. |
| Final `.venv/bin/python tools/verify.py --output-dir /tmp/cjson5-grammar-verify-final` | Passed 178 root Python tests, three native CMake/CTest checks, strict archive/metadata validation and fresh wheel/source installation suites, including the seven Unicode regression methods. Imports identify the intended checkout/artifact. |
| Native ASan/UBSan | Parser/encoder checks and 80,000 seeded JSON5/strict-JSON fuzz/mutation cases passed, with compact width comparisons and failure cleanup. |
| Binding ASan/UBSan | All 178 tests passed on the instrumented final binding in a disposable checkout, including async responsiveness/cancellation/concurrency. All library source hashes match the measured implementation. LeakSanitizer was disabled for the host Python; the macOS runtime was re-exported for nested processes. |
| Package descriptions | Fresh sdist README/PKG-INFO and wheel METADATA descriptions match the current README. |
| Maintenance | Actionlint passed; offline Markdown/local fragments: 419 links, 339 OK, 80 excluded, zero errors. `git diff --check` passed. |
| Review limits | Local Codex self-review; current-head remote runtime/platform CI and all 25 portable wheels require their own evidence. No publication or merge is performed. |

### Unicode follow-up identities

Reports/docs are added after measurement. The following host-local verification
archives contain the final library and refreshed README; their identities are
recorded after building them. These are not portable release artifacts.

| Archive | SHA-256 |
| --- | --- |
| `cjson5-0.1.2-cp315-cp315-macosx_27_0_arm64.whl` | `a47b0dfb7304a41604ab4960fbc27ee31a3bd5e02e003a9406a43eeb39914b64` |
| `cjson5-0.1.2.tar.gz` | `1f4b7b1131b30526d6b1f0446e3ebdb2ed3c624750714bff1c36220f96c42bab` |

| Log | SHA-256 |
| --- | --- |
| `cjson5-grammar-verify-final.log` | `37b4aceec4335dc2a1094b73897bdbbeed5210f8e0e7cfc97a3c7847c7d1db23` |
| `cjson5-grammar-final-build.log` | `7668c12e39ed183bb3a3949b785a44199567957ab8c6c9552d568ab4b37f5ead` |
| `cjson5-grammar-native-asan.log` | `22b1b7c0f9a42eadbf93f5ab3908d5612ae40ac4c2790bc31dfbe1854bd86f6a` |
| `cjson5-grammar-asan-build.log` | `a1fa8a5c329d38aa0b77399bea41559877b1af1ca152ddaef65b9e39c506c7e8` |
| `cjson5-grammar-binding-asan.log` | `d8b390a8b34504fa2c6a0439d9c47a2dfd9eb7a29b4327bdf4c5fb0ca3e6eebb` |
| `cjson5-grammar-final-release-benchmarks.log` | `6782de5122cb050c8ff9e2a963af4dfb3a318c60d73b639428fff7f781a720f2` |

Measured normal extension SHA-256: `00e24732f9f19fd3cc036138c2273e79e41bf663d57ab282e8abae86082f10dd`.
Instrumented extension SHA-256: `061d9e14409876394c77cb44a76cdcd58e55f1bfffc72983bbfedb18eaddc322`.

Final offline link-check log SHA-256: `1fe8e95ee33e6b284a1e04217c6d76cadb2a406de71b2ff8b9fd552abf67d9aa`.
