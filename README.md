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

This README describes release candidate
[`0.1.0rc5`](https://pypi.org/project/cjson5/0.1.0rc5/). Check the
[release evidence](https://github.com/thomaspsk/cjson5/blob/main/docs/releasing.md#release-evidence)
for publication status, artifact hashes and results from the tagged build and
package-index installations. Each candidate requires its own validation.

Install the exact prerelease with:

```sh
python -m pip install cjson5==0.1.0rc5
```

For a source checkout, use Python 3.11+ and a C++14 compiler:

```sh
python -m pip install .
```

To install this candidate during its TestPyPI rehearsal:

```sh
python -m pip install --index-url https://test.pypi.org/simple/ --only-binary=:all: --no-deps cjson5==0.1.0rc5
```

The wheel targets are GIL-enabled CPython 3.11–3.14 on:

- Linux x86-64 and arm64, glibc 2.28+.
- macOS Intel and Apple silicon, macOS 11+.
- Windows x64.

CI builds and tests the full matrix for build-relevant changes; documentation
and maintenance changes use [targeted checks](docs/verification.md#change-selection).
Tagged release builds and package-index installation checks establish
availability for each candidate separately.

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

## Speed and memory

For 10,000 nested records as UTF-8 JSON, published rc4 took **35% less time
to decode** and **75% less time to encode** than rc3. Peak memory
fell **25% when decoding** and **33% when encoding**. The decoded objects
occupy **36% less space**.

The same run compared all eight libraries. Each encode produces compact
UTF-8 bytes, including conversion for libraries that return text.

| Library | Decode | Decode peak | Decoded size | Encode | Encode peak |
| --- | ---: | ---: | ---: | ---: | ---: |
| orjson | 6.18 ms | 48.7 MiB | 7.39 MiB | 1.35 ms | 38.1 MiB |
| msgspec | 6.71 ms | 44.8 MiB | 7.55 MiB | 1.69 ms | 38.5 MiB |
| MeteorJSON | 6.73 ms | 48.9 MiB | 7.39 MiB | 2.07 ms | 38.0 MiB |
| ujson | 9.09 ms | 48.2 MiB | 11.08 MiB | 6.38 ms | 39.2 MiB |
| **cjson5 (PyPI rc4)** | **10.77 ms** | **49.6 MiB** | **7.03 MiB** | **5.66 ms** | **45.0 MiB** |
| python-rapidjson | 12.21 ms | 46.9 MiB | 7.55 MiB | 5.90 ms | 39.1 MiB |
| Python’s `json` | 12.77 ms | 45.5 MiB | 7.55 MiB | 10.89 ms | 39.2 MiB |
| pyjson5 | 13.83 ms | 48.3 MiB | 11.08 MiB | 11.37 ms | 38.1 MiB |
| cjson5 (PyPI rc3) | 16.47 ms | 66.5 MiB | 10.92 MiB | 23.02 ms | 67.1 MiB |

**Peak** includes the whole Python process. **Decoded size** estimates the
space used by the returned objects, counting shared strings once. Both
cjson5 packages are published PyPI wheels. Numbers are medians on an Apple
M1 Max with Python 3.12. Some tiny byte-input cases were slightly slower
in rc4. [See all workloads, tested versions and measurement limits.](docs/benchmarking.md#published-rc3-versus-rc4)

## Contributing and development

[Report a bug or propose a feature](https://github.com/thomaspsk/cjson5/issues/new/choose),
or open a PR against `main`. A separate issue is optional. For suspected
vulnerabilities, follow [private security reporting](SECURITY.md).

Read [CONTRIBUTING.md](CONTRIBUTING.md) and the [workflow](docs/workflow.md).
Humans and agents use the same [repository guidance](AGENTS.md). To build and check:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install --require-hashes -r requirements/dev.txt
.venv/bin/python tools/verify.py
```

Use `.venv\Scripts\python.exe` on Windows. Full verification requires a C++14
compiler and CMake 3.22+; see [verification](docs/verification.md) for setup,
additional sanitizers and troubleshooting. Documentation-only changes need link
and consistency checks.

- [API reference](https://github.com/thomaspsk/cjson5/blob/main/docs/api.md)
- [Changelog](https://github.com/thomaspsk/cjson5/blob/main/CHANGELOG.md)
- [Release rollout](https://github.com/thomaspsk/cjson5/blob/main/docs/releasing.md)
- [Development status](docs/development.md), [architecture](architecture.md) and [requirements](requirements.md)
- [Performance benchmarks and version history](docs/benchmarking.md)

The project is dedicated to the public domain under
[CC0 1.0 Universal](https://github.com/thomaspsk/cjson5/blob/main/LICENSE).
Bundled Unicode data retains its
[Unicode License v3 notice](https://github.com/thomaspsk/cjson5/blob/main/docs/UNICODE-LICENSE.txt).
