# cjson5

Read and write [JSON5](https://spec.json5.org/) configuration files from Python,
with a C++14 core, a familiar `loads`/`load`/`dumps`/`dump` interface, and explicit
asyncio APIs. There are no runtime dependencies.

cjson5 focuses on configuration files that people and AI tools need to understand
and edit. Correctness, clear errors and a familiar Python interface take priority
over speed claims.

## Why JSON5 for configuration?

Comments keep the reasoning beside the settings:

```json5
{
  // Uploads can take 30 seconds; leave time for the response too.
  timeout_seconds: 45,

  // The API cannot deduplicate requests. Retrying may create duplicate uploads.
  retries: 0,

  // Our vendor account allows only two uploads at once.
  max_parallel_uploads: 2,
}
```

Python receives ordinary objects. Unquoted identifier keys, single-quoted strings
and trailing commas make the source easier to edit by hand. The context lives in
the source file: cjson5 discards comments when loading and does not restore them
when dumping. It does not preserve annotated files through a load/edit/dump cycle.

## Installation and release status

Version **0.1.13** (tag `v0.1.13`) is published on
[PyPI](https://pypi.org/project/cjson5/0.1.13/) and
[GitHub](https://github.com/thomaspsk/cjson5/releases/tag/v0.1.13).
It fuses the default encoding path behind a size gate and refreshed its
[full eight-library comparison](https://github.com/thomaspsk/cjson5/blob/main/docs/benchmarking.md#0113-candidate). The
[release evidence](https://github.com/thomaspsk/cjson5/blob/main/docs/releasing.md#published-stable-release--0113)
records the completed tagged build, exact-artifact promotion and installation
checks on both indexes.

Version **0.1.12** (tag `v0.1.12`) is published on
[PyPI](https://pypi.org/project/cjson5/0.1.12/) and
[GitHub](https://github.com/thomaspsk/cjson5/releases/tag/v0.1.12).
It optimizes the malformed-document error path and refreshed its
[full eight-library comparison](https://github.com/thomaspsk/cjson5/blob/main/docs/benchmarking.md#0112-candidate). The
[release evidence](https://github.com/thomaspsk/cjson5/blob/main/docs/releasing.md#published-stable-release--0112)
records the completed tagged build, exact-artifact promotion and installation
checks on both indexes.

Version **0.1.11** (tag `v0.1.11`) is published on
[PyPI](https://pypi.org/project/cjson5/0.1.11/) and
[GitHub](https://github.com/thomaspsk/cjson5/releases/tag/v0.1.11). It targets
escaped-string decoding; see
[decoder measurements](#0111-decoder-strings) and its
[historical comparison](https://github.com/thomaspsk/cjson5/blob/main/docs/benchmarking.md#0111-candidate). The
[release evidence](https://github.com/thomaspsk/cjson5/blob/main/docs/releasing.md#published-stable-release--0111)
records the completed tagged build, exact-artifact promotion and installation
checks on both indexes.

Version **0.1.10** (tag `v0.1.10`) is published on
[PyPI](https://pypi.org/project/cjson5/0.1.10/). It fixes
malformed-binary error classification and strict-mode surrogate acceptance;
see [decode correctness](#0110-decoding-correctness) and its
[historical comparison](https://github.com/thomaspsk/cjson5/blob/main/docs/benchmarking.md#0110-candidate). The
[release evidence](https://github.com/thomaspsk/cjson5/blob/main/docs/releasing.md#published-stable-release--0110)
records the completed tagged build, exact-artifact promotion and index
installation checks.

Earlier **0.1.9** remains available on [PyPI](https://pypi.org/project/cjson5/0.1.9/)
and [GitHub](https://github.com/thomaspsk/cjson5/releases/tag/v0.1.9), with
[release evidence](https://github.com/thomaspsk/cjson5/blob/main/docs/releasing.md#published-stable-release--019).
Its [decoder measurements](https://github.com/thomaspsk/cjson5/blob/main/docs/benchmarking.md#019-decoding)
remain historical; this release makes no new HTTP throughput claim.

Install 0.1.13 from PyPI:

```sh
python -m pip install cjson5==0.1.13
```

If `uv` reports that a newly published version is unavailable, refresh its
cached package metadata:

```sh
uv pip install --refresh-package cjson5 cjson5==0.1.13
```

For a source checkout, use Python 3.11+ and a C++14 compiler:

```sh
python -m pip install .
```

The same 0.1.13 artifacts are available from the completed TestPyPI rehearsal:

```sh
python -m pip install --index-url https://test.pypi.org/simple/ --only-binary=:all: --no-deps cjson5==0.1.13
```

The wheel targets are GIL-enabled CPython 3.11–3.15 on:

- Linux x86-64 and arm64, glibc 2.28+.
- macOS Intel and Apple silicon, macOS 11+.
- Windows x64.

CI builds and tests the full matrix for build-relevant changes; documentation
and maintenance changes use [targeted checks](https://github.com/thomaspsk/cjson5/blob/main/docs/verification.md#change-selection).
Tagged release builds and package-index installation checks establish
availability for each release separately.

Source installation also requires Python development headers. PyPy,
free-threaded builds, subinterpreters and Alpine/musl wheels are outside the
initial release targets.

## Quick start

```python
import cjson5

settings = cjson5.loads("{port: +8080, tags: ['dev',], /* local config */}")
# {'port': 8080, 'tags': ['dev']}

text = cjson5.dumps(settings, indent=2, quote_keys=False, trailing_commas=True)

with open('settings.json5', encoding='utf-8') as fp:
    settings = cjson5.load(fp, allow_duplicate_keys=False)

with open('settings.json5', 'w', encoding='utf-8') as fp:
    cjson5.dump(settings, fp, indent=2)

try:
    cjson5.loads('{broken: }')
except cjson5.JSON5DecodeError as exc:
    print(exc.lineno, exc.colno, exc.msg)
```

The library supports JSON5 1.0 syntax, including Unicode identifier keys,
comments, both string quotes, trailing commas, hexadecimal numbers, Infinity and
NaN. Unicode categories are pinned to Unicode 15.0.0. Binary input supports
UTF-8/16/32 detection.

Output defaults to double-quoted keys/strings, insertion order, ASCII escapes and
no trailing comma. Use `allow_nan=False` with default formatting for strict JSON
output. Numeric/object hooks, formatting options, resource limits, exceptions
and public type declarations are documented in the
[API reference](https://github.com/thomaspsk/cjson5/blob/main/docs/api.md).
The function-level interface is inspired by stdlib `json`; encoder/decoder
classes, `cls`, `raw_decode` and `iterencode` are outside the current API.

## Asyncio

```python
async def parse_config(text):
    return await cjson5.aloads(text, allow_duplicate_keys=False)

async def update_config(reader, writer):
    settings = await cjson5.aload(reader)
    await cjson5.adump(settings, writer, indent=2)
```

`aloads`/`adumps` accept in-memory values; `aload`/`adump` require coroutine-function
stream methods. Writers accept text, so an asyncio byte-oriented `StreamWriter`
needs a text adapter. Native parsing/rendering runs in cancellable workers with
the GIL released. Python conversion/snapshotting yields cooperatively;
synchronous hooks run on the awaiting task's event-loop thread with its context.
See the [async contract](https://github.com/thomaspsk/cjson5/blob/main/docs/api.md#async-execution-and-cancellation)
for cancellation, callback and concurrency semantics.

## Limits and stream ownership

Calls buffer complete documents in memory. Streams remain open and unflushed;
no function opens a path for you. Callbacks, sorting, scalar conversions,
allocations and cleanup can delay the event loop. Cancellation cannot undo an
in-flight write. These APIs promise neither constant memory nor real-time latency.
Bulk processing of huge datasets is outside the project's focus.

For small untrusted configuration documents, an initial application profile is:

```python
settings = cjson5.loads(source, max_size=65536, max_depth=32,
                        max_int_digits=128, allow_duplicate_keys=False)
```

Choose limits for your application's legitimate inputs. Size caps are not total
memory budgets, and callbacks can allocate or block independently. See the
[measured limits](https://github.com/thomaspsk/cjson5/blob/main/docs/performance.md)
and [stream contract](https://github.com/thomaspsk/cjson5/blob/main/docs/api.md#input-output-and-streams).

## JSON services

Use strict JSON syntax for request bodies, and opt into common response types:

```python
request_value = cjson5.loads(body, strict_json=True)
response_bytes = cjson5.dumps_bytes(
    response_value, native_types=True, non_str_keys=True, omit_microseconds=True, utc_z=True,
    ensure_ascii=False, separators=(',', ':'), allow_nan=False,
)
```

`native_types` handles datetime/date/UUID values and dataclass instances. Existing
basic non-string dictionary keys remain supported; `non_str_keys=True` adds
datetime/date/UUID keys. These options are shared with
the async APIs; `dumps_bytes` is synchronous. Choose timestamp formatting to match
your wire contract. Without opt-in conversion, `default` retains its customization
role. See [exact semantics](https://github.com/thomaspsk/cjson5/blob/main/docs/api.md).

## Speed and memory

### 0.1.11 decoder strings

The **0.1.11 source candidate** reduces work on escaped input.
Matched local strict-JSON UTF-8 decoding, seven calibrated rounds on CPython 3.15.3:

| Body | 0.1.10 | 0.1.11 candidate | Less time |
| --- | ---: | ---: | ---: |
| Unicode with newline escapes | 418 µs | 274 µs | 34% |
| One late escape in a BMP body | 414 µs | 279 µs | 33% |
| Long fields with trailing escapes | 358 µs | 209 µs | 42% |
| Short quote/backslash/newline escapes | 195 µs | 181 µs | 7% |

Plain ASCII, unescaped Unicode and tiny calls stay within about 2% in these
measurements. The change targets plain-run scanning and redundant ASCII width
checks; byte normalization, general Unicode construction and per-call overhead
remain. Dense escaping costs about 3–7% more in the focused controls; short strings
stay within 1–3%. Syntax, callback safety, strict scalar validation and encoding detection
are preserved. These are serialization measurements, not hs-utils HTTP results.
See [profiles, complete samples and verification](https://github.com/thomaspsk/cjson5/blob/main/docs/benchmarking.md#0111-decoding-strings).

### 0.1.10 decoding correctness

Version 0.1.10 changes two input policies across sync and async APIs:

| Input | 0.1.10 behavior |
| --- | --- |
| Malformed UTF-8/16/32 bytes | `JSON5DecodeError`, catchable as `json.JSONDecodeError`; original codec error is `__cause__`. |
| Unpaired surrogate in a strict input string/key | Reject before hooks with `JSON5DecodeError`. |
| Adjacent escaped high/low surrogate pair | Combine and accept. |
| Isolated surrogate in default JSON5 mode | Preserve the documented code point. |

Malformed-byte diagnostics use replacement text only to display the source and
locate the error. Input is never accepted through replacement decoding.
Callback/I/O exceptions retain their identity, and arbitrary-size integers remain
exact. See [API compatibility and coordinates](https://github.com/thomaspsk/cjson5/blob/main/docs/api.md#limits-and-errors).
Strict Unicode checks add about 4% on the measured Unicode body; tiny, ASCII
and escaped-body medians change about 1–2%. See the
[matched policy-cost measurements](https://github.com/thomaspsk/cjson5/blob/main/docs/benchmarking.md#valid-input-cost-of-the-correctness-policies).
The 0.1.10 correctness patch did not establish new HTTP throughput gains;
the current source comparison below measures the 0.1.13 candidate.

<!-- BEGIN GENERATED BENCHMARK COMPARISON -->
<!-- benchmark-report: benchmarks/results/v0.1.13-2026-12-31.json -->

### 0.1.13 comparison

For 10,000 nested records as UTF-8 JSON, **cjson5 0.1.13**
(tag name `v0.1.13`) was measured from source commit `c32700d`.
Publication status is recorded in [installation and release status](#installation-and-release-status).
Each encode produces compact UTF-8 bytes. This cross-library harness
retains its text-to-UTF-8 adapter for cjson5. The benchmark guide
separately records direct `dumps_bytes` and native-type workloads.

| Library | Decode | Decode peak | Decoded size | Encode | Encode peak |
| --- | ---: | ---: | ---: | ---: | ---: |
| orjson | 5.64 ms | 49.11 MiB | 7.39 MiB | 1.39 ms | 38.53 MiB |
| msgspec | 6.05 ms | 45.47 MiB | 7.55 MiB | 1.76 ms | 39.55 MiB |
| MeteorJSON | 6.26 ms | 49.31 MiB | 7.39 MiB | 2.07 ms | 38.95 MiB |
| ujson | 8.32 ms | 48.67 MiB | 11.08 MiB | 6.65 ms | 39.88 MiB |
| **cjson5 (0.1.13)** | 9.00 ms | 50.97 MiB | 7.03 MiB | 5.12 ms | 48.52 MiB |
| python-rapidjson | 11.42 ms | 47.72 MiB | 7.55 MiB | 5.99 ms | 40.41 MiB |
| Python’s `json` | 11.74 ms | 45.94 MiB | 7.55 MiB | 8.60 ms | 39.97 MiB |
| pyjson5 | 12.94 ms | 49.02 MiB | 11.08 MiB | 11.25 ms | 39.19 MiB |

**Peak** includes the whole Python process. **Decoded size** estimates distinct
returned objects, counting shared strings once. All rows come from the same
2027-01-01 run on macOS arm64 with CPython 3.15.3:
five timing rounds and three memory probes per row. These are workload-specific
medians, not a general speed guarantee.
[Measured versions, samples and build identity](https://github.com/thomaspsk/cjson5/blob/main/benchmarks/results/v0.1.13-2026-12-31.json) ·
[All workloads and measurement limits](https://github.com/thomaspsk/cjson5/blob/main/docs/benchmarking.md#0113-candidate).

<!-- END GENERATED BENCHMARK COMPARISON -->

Earlier [full comparisons](https://github.com/thomaspsk/cjson5/blob/main/docs/benchmarking.md#014-candidate)
and [response-encoding measurements](https://github.com/thomaspsk/cjson5/blob/main/docs/benchmarking.md#014-response-encoding)
remain in benchmark history under their measured versions.

## Contributing and development

[Report a bug or propose a feature](https://github.com/thomaspsk/cjson5/issues/new/choose),
or open a PR against `main`. A separate issue is optional. For suspected
vulnerabilities, follow [private security reporting](https://github.com/thomaspsk/cjson5/blob/main/SECURITY.md).

Read [CONTRIBUTING.md](https://github.com/thomaspsk/cjson5/blob/main/CONTRIBUTING.md) and the [workflow](https://github.com/thomaspsk/cjson5/blob/main/docs/workflow.md).
Humans and agents use the same [repository guidance](https://github.com/thomaspsk/cjson5/blob/main/AGENTS.md). To build and check:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install --require-hashes -r requirements/dev.txt
.venv/bin/python tools/verify.py
```

Use `.venv\Scripts\python.exe` on Windows. Full verification requires a C++14
compiler and CMake 3.22+; see [verification](https://github.com/thomaspsk/cjson5/blob/main/docs/verification.md) for setup,
additional sanitizers and troubleshooting. Documentation-only changes need link
and consistency checks.

- [API reference](https://github.com/thomaspsk/cjson5/blob/main/docs/api.md)
- [Changelog](https://github.com/thomaspsk/cjson5/blob/main/CHANGELOG.md)
- [Release rollout](https://github.com/thomaspsk/cjson5/blob/main/docs/releasing.md)
- [Development status](https://github.com/thomaspsk/cjson5/blob/main/docs/development.md), [architecture](https://github.com/thomaspsk/cjson5/blob/main/architecture.md) and [requirements](https://github.com/thomaspsk/cjson5/blob/main/requirements.md)
- [Performance benchmarks and version history](https://github.com/thomaspsk/cjson5/blob/main/docs/benchmarking.md)

The project is dedicated to the public domain under
[CC0 1.0 Universal](https://github.com/thomaspsk/cjson5/blob/main/LICENSE).
Bundled Unicode data retains its
[Unicode License v3 notice](https://github.com/thomaspsk/cjson5/blob/main/docs/UNICODE-LICENSE.txt).
