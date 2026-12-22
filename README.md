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

Version **0.1.8** (tag `v0.1.8`) optimizes non-ASCII text encoding.
See the [matched measurements below](#speed-and-memory) and the refreshed
[eight-library comparison](#018-comparison).
Package and release pages: [PyPI](https://pypi.org/project/cjson5/0.1.8/)
and [GitHub](https://github.com/thomaspsk/cjson5/releases/tag/v0.1.8).
The [live release evidence](https://github.com/thomaspsk/cjson5/blob/main/docs/releasing.md#planned-stable-release--018)
records publication status, artifact hashes and completed verification results;
release gates remain pending until their results are recorded there.
The previous [0.1.7 release evidence](https://github.com/thomaspsk/cjson5/blob/main/docs/releasing.md#published-stable-release--017)
and [baseline encoder measurements](https://github.com/thomaspsk/cjson5/blob/main/docs/benchmarking.md#017-baseline-encoding)
remain historical.

Install the exact version:

```sh
python -m pip install cjson5==0.1.8
```

If `uv` reports that a newly published version is unavailable, refresh its
cached package metadata:

```sh
uv pip install --refresh-package cjson5 cjson5==0.1.8
```

For a source checkout, use Python 3.11+ and a C++14 compiler:

```sh
python -m pip install .
```

The TestPyPI rehearsal uses the same pinned version:

```sh
python -m pip install --index-url https://test.pypi.org/simple/ --only-binary=:all: --no-deps cjson5==0.1.8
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

### 0.1.8 non-ASCII encoding (source measurements)

Profiling separated traversal, rendering and Python result construction. The
largest non-ASCII penalty came from decoding the complete UTF-8 output back into
a Python string. Eligible synchronous `dumps` calls now render owned native
Latin-1, BMP or wider Unicode units and construct the Python string directly.
The same writer validates/copies safe fields together and retains shared escaping.
Callback protection and the single traversal remain intact.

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

Every timed output is checked against the Python oracle; compatible bytes also
match pinned MeteorJSON. These are serialization timings, not HTTP throughput.
`dumps_bytes` retains UTF-8 output; decoding and type policies are unchanged.
Native buffers for BMP/astral text use two/four bytes per character, so memory
is a measured tradeoff. Raw samples, profiles, memory and verification limits are
in the [benchmark record](https://github.com/thomaspsk/cjson5/blob/main/docs/benchmarking.md#018-unicode-encoding).
The [0.1.7 baseline encoder results](https://github.com/thomaspsk/cjson5/blob/main/docs/benchmarking.md#017-baseline-encoding)
remain historical.

<!-- BEGIN GENERATED BENCHMARK COMPARISON -->
<!-- benchmark-report: benchmarks/results/v0.1.8-2026-12-22.json -->

### 0.1.8 comparison

For 10,000 nested records as UTF-8 JSON, **cjson5 0.1.8**
(tag name `v0.1.8`) was measured from source commit `8a437a0`.
Publication status is recorded in [installation and release status](#installation-and-release-status).
Each encode produces compact UTF-8 bytes. This cross-library harness
retains its text-to-UTF-8 adapter for cjson5; direct `dumps_bytes`
and native types are measured separately above.

| Library | Decode | Decode peak | Decoded size | Encode | Encode peak |
| --- | ---: | ---: | ---: | ---: | ---: |
| orjson | 5.89 ms | 49.22 MiB | 7.39 MiB | 1.45 ms | 38.52 MiB |
| msgspec | 6.48 ms | 45.78 MiB | 7.55 MiB | 1.86 ms | 38.89 MiB |
| MeteorJSON | 6.58 ms | 49.39 MiB | 7.39 MiB | 2.16 ms | 39.03 MiB |
| ujson | 9.01 ms | 49.00 MiB | 11.08 MiB | 6.85 ms | 39.81 MiB |
| **cjson5 (0.1.8)** | 10.01 ms | 51.19 MiB | 7.03 MiB | 5.11 ms | 49.05 MiB |
| python-rapidjson | 12.11 ms | 47.78 MiB | 7.55 MiB | 6.10 ms | 39.91 MiB |
| Python’s `json` | 12.27 ms | 46.05 MiB | 7.55 MiB | 8.88 ms | 40.03 MiB |
| pyjson5 | 13.74 ms | 49.08 MiB | 11.08 MiB | 11.39 ms | 38.55 MiB |

**Peak** includes the whole Python process. **Decoded size** estimates distinct
returned objects, counting shared strings once. All rows come from the same
2026-12-22 run on macOS arm64 with CPython 3.15.3:
five timing rounds and three memory probes per row. These are workload-specific
medians, not a general speed guarantee.
[Measured versions, samples and build identity](https://github.com/thomaspsk/cjson5/blob/main/benchmarks/results/v0.1.8-2026-12-22.json) ·
[All workloads and measurement limits](https://github.com/thomaspsk/cjson5/blob/main/docs/benchmarking.md#018-candidate).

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
