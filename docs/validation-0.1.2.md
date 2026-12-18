# 0.1.2 preparation validation

The requested draft PR combines all local library, documentation, benchmark and
Python 3.15 changes on `codex/prepare-0.1.2`, targeting `main`. Package version
is 0.1.2 (stable), not an RC. No tag or package publication is authorized by this
PR request. Remote CI, portable wheels and index publication remain pending.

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
