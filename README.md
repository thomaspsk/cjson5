# cjson5

Read and write [JSON5](https://spec.json5.org/) configuration files from Python,
with a C++14 core, a familiar `loads`/`load`/`dumps`/`dump` interface, and explicit
asyncio APIs.

cjson5 is built for configuration files that people and AI tools need to read,
understand and edit. Comments keep the reasoning beside the settings, and Python
receives ordinary objects your application can use.

Correctness, clear errors and a familiar Python interface take priority over
speed claims. Bulk processing of huge datasets is outside the project's focus.
Calls buffer complete documents in memory; see the
[measured limits](https://github.com/thomaspsk/cjson5/blob/main/docs/performance.md)
when choosing input sizes.

## Why JSON5 for configuration?

A value tells you what a setting is. It does not always tell you why it was
chosen, or what might break if you change it. Consider this upload client
configuration in JSON:

```json
{
  "timeout_seconds": 45,
  "retries": 0,
  "max_parallel_uploads": 2
}
```

The same configuration in JSON5 can carry that context alongside the data:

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

Both describe the same values. The comments explain the constraints behind
them, so a person or an AI assistant editing the source has more to work with
than the field names alone. JSON5 also allows unquoted identifier keys,
single-quoted strings and trailing commas, making files easier to edit by hand.
See the [JSON5 overview](https://json5.org/) for the format's features and goals.

The context lives in the source file. cjson5 discards comments when loading and
does not restore them when dumping. It reads and writes values; it does not
preserve annotated files through a load/edit/dump cycle.

## Quick start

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

Candidate `0.1.0rc1` has passed the TestPyPI rehearsal; production PyPI publication
is pending. For normal development, install from a checkout with Python 3.11+
and a C++14 compiler:

```sh
python -m pip install .
```

To test the reviewed candidate from TestPyPI without source compilation:

```sh
python -m pip install --index-url https://test.pypi.org/simple/ --only-binary=:all: --no-deps cjson5==0.1.0rc1
```

A production `pip install cjson5==0.1.0rc1` command becomes applicable only after
PyPI promotion. See the release evidence below.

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

## API reference

All names below are available on `cjson5`. Main arguments (`s`, `obj`, `fp`) may
be positional or named; every option is keyword-only. Async functions accept the
same options as their synchronous counterparts and begin work when awaited.
The return values below are the results after awaiting async calls.

### Functions

`**options` below stands for the decoder or encoder options in the following
tables. No function opens a path for you.

| Function | Input / operation | Return |
| --- | --- | --- |
| `loads(s, **options)` | Decode one complete document from `str`, `bytes` or `bytearray`. | Python value |
| `load(fp, **options)` | Read through EOF with synchronous `fp.read(size)`, returning consistently `str` or `bytes`, then decode. | Python value |
| `dumps(obj, **options)` | Encode a supported Python value. | `str` |
| `dump(obj, fp, **options)` | Encode, then write text with synchronous `fp.write(text)`. | `None` |
| `aloads(s, **options)` | Decode an in-memory document asynchronously; same input types as `loads`. | Python value |
| `aload(fp, **options)` | Read through EOF with `await fp.read(size)`, returning consistently `str` or `bytes`, then decode. | Python value |
| `adumps(obj, **options)` | Encode a supported Python value asynchronously. | `str` |
| `adump(obj, fp, **options)` | Encode, then write text with `await fp.write(text)`. | `None` |

Writers accept text and return `None` for a complete write or a positive character
count; short writes are retried. `adump` also awaits an async `drain()` method
when present. Async stream methods must be coroutine functions, usually declared
with `async def`. An asyncio byte-oriented `StreamWriter` needs a text adapter.
Streams remain open and unflushed. See the
[stream contract](https://github.com/thomaspsk/cjson5/blob/main/docs/api.md#input-output-and-streams)
for protocol details.

### Decoder options

These options apply to `loads`, `load`, `aloads` and `aload`.

| Option | Default | Meaning |
| --- | --- | --- |
| `object_hook` | `None` | Callable receiving each completed object as a `dict`; its return value replaces that object. |
| `object_pairs_hook` | `None` | Callable receiving each object's ordered list of `(key, value)` pairs, including duplicates when allowed. Takes precedence over `object_hook`. |
| `parse_float` | `None` | Callable receiving the original decimal token containing a point or exponent, such as `'.5'` or `'1e2'`. Default conversion produces `float`. |
| `parse_int` | `None` | Callable receiving the original integer token, such as `'+12'` or `'-0xFF'`. Default conversion produces `int`; custom hooks must handle hexadecimal tokens explicitly. |
| `parse_constant` | `None` | Callable receiving `'Infinity'`, `'-Infinity'` or `'NaN'`. Default conversion produces the corresponding `float`. |
| `allow_duplicate_keys` | `True` | Keep the last value for repeated decoded keys. `False` rejects duplicates with `JSON5DecodeError`, including when object hooks are supplied. |
| `max_depth` | `512` | Maximum container nesting as a nonnegative integer. A scalar root has depth 0; a root object or array has depth 1. |
| `max_size` | `None` | Maximum input size as a nonnegative integer: characters for text, original bytes for binary input, including whitespace/comments. `None` disables this cap. |
| `max_int_digits` | `None` | Positive integer cap on integer magnitude digits in the token's base, excluding sign/base prefix, checked before numeric hooks. `None` retains interpreter defaults. |

Without hooks, objects become `dict`, arrays become `list`, strings become `str`,
integer tokens become `int`, decimal tokens with a point/exponent become `float`,
and `true`/`false`/`null` become `True`/`False`/`None`.

Hooks receive completed children before their parents, after all syntax has been
validated. Hook return values are used without coercion. All hooks are
synchronous, including in async calls; coroutine functions and awaitable results
are rejected. See
[hook semantics](https://github.com/thomaspsk/cjson5/blob/main/docs/api.md#decode-types-and-hooks)
for ordering and numeric token details.

### Encoder options

These options apply to `dumps`, `dump`, `adumps` and `adump`.

| Option | Default | Meaning |
| --- | --- | --- |
| `skipkeys` | `False` | Skip dict keys outside `str`, `int`, `float`, `bool` and `None` when `True`; otherwise raise `TypeError`. Supported non-string keys are converted to strings. |
| `ensure_ascii` | `True` | Escape non-ASCII characters. `False` retains Unicode except characters that must be escaped, isolated surrogates and U+2028/U+2029. |
| `check_circular` | `True` | Reject container cycles with `ValueError`. Depth and replacement-chain guards still apply when `False`. |
| `allow_nan` | `True` | Permit `NaN`, `Infinity` and `-Infinity` for nonfinite floats, including numeric keys. `False` raises `ValueError` for them. |
| `indent` | `None` | `None` uses one line; a positive integer sets spaces per level; zero/negative integers use newlines only. A string supplies indentation using only space, tab, CR or LF. |
| `separators` | `None` | An `(item_separator, key_separator)` tuple of strings. Defaults to `(', ', ': ')` without indentation or `(',', ': ')` with indentation. Custom strings must start with comma/colon respectively, followed only by space, tab, CR or LF. |
| `default` | `None` | Synchronous callable converting unsupported objects to supported values. `None` raises `TypeError` for unsupported values. Replacement graphs undergo the same checks; awaitable results are rejected. |
| `sort_keys` | `False` | Sort retained original dict keys using Python comparison before converting them to strings. Incomparable mixed key types raise `TypeError`. |
| `quote_keys` | `True` | Always quote keys. `False` permits bare keys when they are valid JSON5 identifiers. |
| `quote_style` | `"double"` | Set to `"double"` for `"text"` or `'single'` for `'text'`. Applies to strings and quoted keys. |
| `trailing_commas` | `False` | Add a trailing comma to every nonempty object and array when `True`. |
| `allow_duplicate_keys` | `True` | Permit keys that collide after conversion/decoding. `False` raises `ValueError`, for example for distinct Python keys `1` and `'1'`. |
| `max_depth` | `512` | Maximum container nesting as a nonnegative integer, including callback replacements. Uses the same depth convention as decoding. |
| `max_size` | `None` | Maximum output character count as a nonnegative integer, including formatting. `None` disables this cap. |
| `max_int_digits` | `None` | Positive integer cap on decimal magnitude digits for integer values and keys, excluding the sign. `None` retains interpreter defaults. |

Both decoding and encoding respect the interpreter's active decimal integer
limit, even with an explicit `max_int_digits`. Limits do not bound callback
allocations or total memory. `max_depth` does not accept `None`. Flags require
`bool`; integer limits reject `bool`. Unknown options raise `TypeError`.

Do not mutate input data or share streams concurrently during calls. See
[encoding semantics](https://github.com/thomaspsk/cjson5/blob/main/docs/api.md#encoding-and-formatting)
for supported subclasses, key conversion and round-trip details, and
[async execution](https://github.com/thomaspsk/cjson5/blob/main/docs/api.md#async-execution-and-cancellation)
for cancellation and callback context.

### Errors and warnings

| Name | Base / alias | Meaning |
| --- | --- | --- |
| `JSON5DecodeError` | `json.JSONDecodeError` | Invalid syntax or rejected duplicate input keys. Carries `msg`, `doc`, `pos`, `lineno` and `colno`. |
| `JSONDecodeError` | Alias of `JSON5DecodeError` | The same exception class under a familiar name. |
| `JSON5LimitError` | `ValueError` | A document exceeds a configured or interpreter integer limit. Carries `limit_name`, `limit`, `observed` and source coordinates when available. |
| `JSON5Warning` | `UserWarning` | Warns once per document about raw U+2028/U+2029 in strings. Carries `doc`, `pos`, `lineno` and `colno` for the first occurrence. |

Source positions count Python characters: `pos` is zero-based; `lineno` and
`colno` are one-based. Wrong argument types, unsupported values and invalid stream
protocols raise `TypeError`; invalid option values, disallowed nonfinite output,
duplicate output keys and cycles raise `ValueError`. A chain of more than 512
consecutive `default` replacements raises `RecursionError`. Malformed binary
input raises `UnicodeDecodeError`; allocation failures can raise `MemoryError`.
Callback and I/O exceptions propagate; async cancellation propagates as
`asyncio.CancelledError`. See
[limits and errors](https://github.com/thomaspsk/cjson5/blob/main/docs/api.md#limits-and-errors)
for precise diagnostics and failure behavior.

## How to contribute

Open a [pull request](https://github.com/thomaspsk/cjson5/pulls) against
`thomaspsk/cjson5`, targeting `main`, or
[create an issue](https://github.com/thomaspsk/cjson5/issues/new) to report a bug,
suggest an improvement or propose work for another contributor to pick up.
Issues provide a place to discuss the value and scope of proposed work; the
maintainers prioritize changes that fit the library. A separate issue is optional
when opening a PR.

Describe the problem and intended outcome. For bugs, include a minimal example
and expected versus actual behavior. Before pushing code changes, run the
verification command below and any additional checks relevant to the change;
include the results in your PR. Documentation-only changes need link and
consistency checks.

Humans and agents use the same guidance:

- [Contribution guide](CONTRIBUTING.md) and [workflow](docs/workflow.md).
- [Agent guidance and repository skills](AGENTS.md).
- [Verification skill](.agents/skills/how-to-verify/SKILL.md) and
  [verification guide](docs/verification.md) for setup, checks and troubleshooting.
- [PR template](.github/pull_request_template.md) for behavior, validation, risks
  and AI assistance.

## Development

```sh
python3 -m venv .venv
.venv/bin/python -m pip install --require-hashes -r requirements/dev.txt
.venv/bin/python tools/verify.py
```

Setuptools builds `cjson5._core`. Full verification uses CMake 3.22+ to test the
independent native core; see the [verification guide](docs/verification.md).
Development commands above use POSIX paths; on Windows use
`.venv\Scripts\python.exe`.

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
