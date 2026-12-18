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

## Combined 0.1.2 preparation

Fresh CPython 3.15.3 shared verification, benchmark identities, workflow lint,
local links and final archive validation are recorded here as they complete.
Tagged release builds, 25 portable wheels, other runtime/platform results,
TestPyPI rehearsal and PyPI promotion remain pending.

## Review

Codex assisted implementation, tests, benchmarks, documentation and PR preparation.
Local self-review is not independent human approval. The maintainer reviews and
merges; publication is a separate task.
