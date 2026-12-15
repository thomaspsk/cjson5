# cjson5

Read and write [JSON5](https://spec.json5.org/) from Python, with a C++14 core,
a familiar `loads`/`load`/`dumps`/`dump` interface, and explicit asyncio APIs.

```python
import cjson5

settings = cjson5.loads("{port: +8080, tags: ['dev',], /* local config */}")
# {'port': 8080, 'tags': ['dev']}

text = cjson5.dumps(settings, indent=2, quote_keys=False, trailing_commas=True)
```

The library supports JSON5 1.0 syntax, including Unicode identifier keys, both
string quotes, comments, trailing commas, hexadecimal numbers, Infinity and NaN.
It provides numeric/object hooks, duplicate-key controls, configurable limits,
character-based error locations, type declarations, and no runtime dependencies.
Unicode categories are pinned to Unicode 15.0.0.

## Installation and release status

The first PyPI release, `0.1.0rc1`, is being prepared. Until it is published,
install from a checkout with Python 3.11+ and a C++14 compiler:

```sh
python -m pip install .
```

After the candidate is published, install that exact prerelease with:

```sh
python -m pip install cjson5==0.1.0rc1
```

The initial wheel targets are GIL-enabled CPython 3.11–3.14 on Linux x86-64 and
arm64 (glibc 2.28+), macOS Intel and Apple silicon (11+), and Windows x64.
Wheel availability depends on successful release builds; see the
[rollout and validation status](https://github.com/thomaspsk/cjson5/blob/main/docs/releasing.md).
Installing the source distribution requires a C++14 compiler and Python development
headers. PyPy, free-threaded builds, subinterpreters and Alpine/musl wheels are
outside the initial release targets.

## Files, formatting and errors

```python
with open('settings.json5', encoding='utf-8') as fp:
    settings = cjson5.load(fp, allow_duplicate_keys=False)

with open('settings.json5', 'w', encoding='utf-8') as fp:
    cjson5.dump(settings, fp, indent=2)

try:
    cjson5.loads('{broken: }')
except cjson5.JSON5DecodeError as exc:
    print(exc.lineno, exc.colno, exc.msg)
```

Decoding accepts `str`, `bytes` and `bytearray`, with UTF-8/16/32 detection for
binary input. Encoding supports `dict`, `list`, `tuple`, `str`, `int`, `float`,
`bool` and `None`, plus a `default` callback for other values. Output defaults to
double-quoted keys/strings, insertion order, ASCII escapes and no trailing comma.
Use `allow_nan=False` with default formatting for strict JSON output.

Streams remain open. Calls read or write one complete buffered document; they
do not preserve comments or original formatting. The function-level interface
is inspired by stdlib `json`; classes such as `JSONEncoder`, `cls`, `raw_decode`
and `iterencode` are not implemented. See the
[API reference](https://github.com/thomaspsk/cjson5/blob/main/docs/api.md) for exact semantics.

For small untrusted configuration documents, an initial application profile is:

```python
settings = cjson5.loads(source, max_size=65536, max_depth=32,
                        max_int_digits=128, allow_duplicate_keys=False)
```

Choose limits for your application's legitimate inputs. Size caps are not total
memory budgets, and callbacks can allocate or block independently. See the
[measured limits](https://github.com/thomaspsk/cjson5/blob/main/docs/performance.md).

## Asyncio

```python
async def update_config(reader, writer):
    settings = await cjson5.aload(reader, allow_duplicate_keys=False)
    await cjson5.adump(settings, writer, indent=2)

async def parse_config(text):
    return await cjson5.aloads(text)
```

`aloads`/`adumps` accept in-memory values; `aload`/`adump` require asynchronous
stream methods. Native parsing/rendering runs in cancellable workers with the
GIL released. Python conversion/snapshotting yields cooperatively; synchronous
hooks run on the awaiting task's event-loop thread with its context.

Callbacks, sorting, scalar conversions, allocations and cleanup can delay the
loop. Cancellation stops new hooks/I/O and signals native workers; it cannot
undo an in-flight write. Ordinary blocking files can be explicitly offloaded
with `await asyncio.to_thread(cjson5.load, fp)`; callbacks then run in that worker.
These APIs buffer complete documents and do not promise constant memory or
real-time latency.

## Development and contributing

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -e .
.venv/bin/python -m unittest discover -s tests -v
```

Setuptools builds `cjson5._core`; CMake is optional and tests the independent
native core. Development commands above use POSIX paths; on Windows use
`.venv\Scripts\python.exe`.

- [Contributing](https://github.com/thomaspsk/cjson5/blob/main/CONTRIBUTING.md)
- [API reference](https://github.com/thomaspsk/cjson5/blob/main/docs/api.md)
- [Changelog](https://github.com/thomaspsk/cjson5/blob/main/CHANGELOG.md)
- [Release rollout](https://github.com/thomaspsk/cjson5/blob/main/docs/releasing.md)
- [Development and validation](https://github.com/thomaspsk/cjson5/blob/main/docs/development.md)
- [Architecture](https://github.com/thomaspsk/cjson5/blob/main/architecture.md)
- [Requirements](https://github.com/thomaspsk/cjson5/blob/main/requirements.md)
- [Security reporting](https://github.com/thomaspsk/cjson5/blob/main/SECURITY.md)

The project is dedicated to the public domain under
[CC0 1.0 Universal](https://github.com/thomaspsk/cjson5/blob/main/LICENSE).
Bundled Unicode data retains its
[Unicode License v3 notice](https://github.com/thomaspsk/cjson5/blob/main/docs/UNICODE-LICENSE.txt).
