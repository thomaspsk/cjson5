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

Stable **0.1.4** is published on [PyPI](https://pypi.org/project/cjson5/0.1.4/)
and [GitHub](https://github.com/thomaspsk/cjson5/releases/tag/v0.1.4).
The tagged build and all five architecture installation suites passed. See the
[release evidence](https://github.com/thomaspsk/cjson5/blob/main/docs/releasing.md#release-evidence)
for publication status, artifact hashes and verification results.

Version 0.1.4 includes [response-encoding improvements](https://github.com/thomaspsk/cjson5/blob/main/docs/benchmarking.md#014-response-encoding).

The source checkout is preparing **0.1.5** (planned tag `v0.1.5`, unpublished),
with [datetime/UUID encoding improvements](https://github.com/thomaspsk/cjson5/blob/main/docs/benchmarking.md#015-native-type-encoding).

Install the exact release:

```sh
python -m pip install cjson5==0.1.4
```

For a source checkout, use Python 3.11+ and a C++14 compiler:

```sh
python -m pip install .
```

The same rehearsed files are also available on TestPyPI:

```sh
python -m pip install --index-url https://test.pypi.org/simple/ --only-binary=:all: --no-deps cjson5==0.1.4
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

### 0.1.5 native-type encoding (unpublished)

Matched local `dumps` measurements for 2,000 distinct values, using native
types, compact separators and fractional seconds:

| Values | Baseline | 0.1.5 candidate |
| --- | ---: | ---: |
| Naive datetimes | 605 µs | 190 µs |
| UTC datetimes | 779 µs | 215 µs |
| Shared fixed-offset datetimes | 1189 µs | 211 µs |
| UUIDs | 900 µs | 207 µs |

A 100-record datetime/UUID response fell from 180 to 92 µs. These are medians
of five samples on macOS arm64 / CPython 3.15.3; all output hashes match the
baseline and Python ISO/UUID formatting. CPython 3.12's public-integer fallback
also improved substantially. Custom timezone callbacks still execute per value;
tiny calls, dates and UUIDs retain gaps against MeteorJSON. These measurements
do not establish HTTP throughput or universal parity. [See the profiles, both runtime reports and limits.](https://github.com/thomaspsk/cjson5/blob/main/docs/benchmarking.md#015-native-type-encoding)

### Published 0.1.4 response encoding

Version **0.1.4** (tag `v0.1.4`) removes the extra conversion
traversal when `native_types` or `non_str_keys` is enabled on plain data, and
avoids UTF-32 expansion for long ASCII response fields. A focused before/after
benchmark with both flags enabled measured:

| Synthetic response | Baseline | 0.1.4 candidate |
| --- | ---: | ---: |
| Small response | 2.29 µs | 1.30 µs |
| 84 KB page | 290 µs | 86 µs |
| 844 KB response | 2.89 ms | 0.82 ms |

These are medians of five samples on macOS arm64 with CPython 3.15.3, using
`dumps`, compact separators, `ensure_ascii=False` and `allow_nan=False`.
The baseline and candidate have identical output hashes. Flag-free large
encoding also took about one-third of its baseline time; Unicode gains were
small. These local serialization measurements do not establish hs-utils HTTP
throughput or MeteorJSON parity. [See the reports, profiling and verification evidence.](https://github.com/thomaspsk/cjson5/blob/main/docs/benchmarking.md#014-response-encoding)

### 0.1.4 comparison

For 10,000 nested records as UTF-8 JSON, **cjson5 0.1.4** (tag `v0.1.4`)
was measured from source commit `15ff5c0` alongside seven reference
libraries, before publication. Each encode produces compact UTF-8 bytes. This
cross-library harness retains its text-to-UTF-8 adapter for cjson5;
direct `dumps_bytes` is measured separately in the service workload.

| Library | Decode | Decode peak | Decoded size | Encode | Encode peak |
| --- | ---: | ---: | ---: | ---: | ---: |
| orjson | 5.96 ms | 49.3 MiB | 7.39 MiB | 1.43 ms | 38.7 MiB |
| msgspec | 6.47 ms | 45.7 MiB | 7.55 MiB | 1.84 ms | 39.5 MiB |
| MeteorJSON | 6.56 ms | 49.5 MiB | 7.39 MiB | 2.16 ms | 38.8 MiB |
| ujson | 8.92 ms | 49.0 MiB | 11.08 MiB | 6.90 ms | 40.0 MiB |
| **cjson5 (0.1.4)** | 10.12 ms | 51.2 MiB | 7.03 MiB | 5.93 ms | 48.8 MiB |
| python-rapidjson | 12.24 ms | 47.7 MiB | 7.55 MiB | 6.22 ms | 40.6 MiB |
| Python’s `json` | 12.36 ms | 46.1 MiB | 7.55 MiB | 8.91 ms | 40.3 MiB |
| pyjson5 | 13.63 ms | 49.1 MiB | 11.08 MiB | 11.38 ms | 38.9 MiB |

**Peak** includes the whole Python process. **Decoded size** estimates distinct
returned objects, counting shared strings once. All rows come from the same
2026-12-20 run on macOS arm64 with CPython 3.15.3: five timing rounds and three
memory probes per row. These are workload-specific medians, not a general speed
guarantee. [See all workloads, build identity and measurement limits.](https://github.com/thomaspsk/cjson5/blob/main/docs/benchmarking.md#014-candidate)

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
