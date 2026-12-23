# Python API

Status: the synchronous `loads`, `load`, `dumps`, `dump`, exceptions and warnings
and asyncio counterparts below are implemented through M3.
[Requirements](../requirements.md) define scope. Familiar names/defaults take
inspiration from [Python json](https://docs.python.org/3.14/library/json.html);
cjson5 is not a drop-in replacement. cls, encoder/decoder classes, raw_decode, iterencode,
the stdlib decoder `strict` keyword and arbitrary extension keywords remain deferred.
Use `strict_json=True` for JSON syntax validation.

## Function surface

```python
loads(s, *, object_hook=None, object_pairs_hook=None,
      parse_float=None, parse_int=None, parse_constant=None,
      allow_duplicate_keys=True, max_depth=512, max_size=None,
      max_int_digits=None, strict_json=False)

load(fp, *, <same decoder options>)

dumps(obj, *, skipkeys=False, ensure_ascii=True, check_circular=True,
      allow_nan=True, indent=None, separators=None, default=None,
      sort_keys=False, quote_keys=True, quote_style='double',
      trailing_commas=False, allow_duplicate_keys=True,
      max_depth=512, max_size=None, max_int_digits=None,
      native_types=False, omit_microseconds=False, utc_z=False, non_str_keys=False)

dumps_bytes(obj, *, <same encoder options>)

dump(obj, fp, *, <same encoder options>)

async def aloads(s, *, <same decoder options>): ...
async def aload(fp, *, <same decoder options>): ...
async def adumps(obj, *, <same encoder options>): ...
async def adump(obj, fp, *, <same encoder options>): ...
```

Angle-bracket entries above are signature shorthand, not executable Python.
All synchronous options are validated before stream I/O or default callbacks.
All options are keyword-only; the main arguments can be positional or named.
Unknown keywords raise TypeError. Flags require bool, hooks require callable or
None, integer limits require int excluding bool. Limits and write counts use
the base integer value even for subclasses. Invalid values raise ValueError.
Async functions validate when awaited and return the same eventual values as
their sync counterparts. They do not start work merely by creating a coroutine.

## Input, output and streams

| API | Input | Return |
| --- | --- | --- |
| loads/aloads | str, bytes, bytearray | Python value |
| load | synchronous fp.read(size) -> str or bytes | Python value |
| aload | await fp.read(size) -> str or bytes | Python value |
| dumps/adumps | supported Python value | str |
| dumps_bytes | supported Python value | UTF-8 bytes |
| dump | synchronous fp.write(str) | None |
| adump | await fp.write(str) | None |

Do not mutate input graphs or share streams concurrently during calls.
No implicit path opening, memoryview acceptance or general iterator protocol in
the initial API. Readers must return one consistent type; empty str/bytes means
EOF. A reader may return fewer units than requested without signaling EOF.
Use 64 Ki-unit read/write chunks initially. For the initial async protocol,
read/write/drain methods must be recognized as coroutine functions by
inspect.iscoroutinefunction and return awaitables. Validate this before calling
them; do not guess whether a synchronous method will block by calling it. Invalid
synchronous methods raise TypeError. Functions that merely return a Future require
an explicit async-def adapter under this initial policy.

Identifier and whitespace categories are pinned to Unicode 15.0.0; see
[Unicode generation record](history.md#unicode-data) for generation and attribution.

Text input is used as supplied. Binary input accepts UTF-8, UTF-16 and UTF-32,
detecting a BOM first (UTF-32 before UTF-16), otherwise using the stdlib-json-style
leading-byte zero patterns, then defaulting to UTF-8. Decode strictly; malformed
encodings raise `JSON5DecodeError` (also a `json.JSONDecodeError`), with the original
`UnicodeDecodeError` as `__cause__`. This applies to every decode entry point,
with or without strict JSON and hooks. Remove an encoding BOM during binary decoding;
a textual U+FEFF is JSON5 whitespace and remains part of source coordinates.
No `encoding=` keyword. Unsupported binary encodings must not be guessed from a
system locale. Snapshot mutable bytearray input before native access.

Read from the stream's current position through EOF and parse exactly one
document. Reading may consume buffered input beyond the location of a syntax
error. Streams remain open; no seeking, flush, close or atomic-write promise.

Writers may return None (entire chunk accepted) or a positive character count.
Retry a short write with the unconsumed suffix; zero/negative/oversized counts or
invalid result types raise OSError/TypeError as appropriate. adump awaits each
write before starting the next. If the async writer exposes async drain(), await
it after each accepted chunk. Asyncio's byte-oriented StreamWriter is not a text
writer under this protocol; use an explicit encoding adapter. Neither adump nor
dump automatically adds a newline. Serialization errors are detected before
writing in the initial buffered implementation; `load` also buffers the complete
remaining input before parsing. Input `max_size` is checked as chunks arrive.
I/O failures can leave partial data.

`dumps_bytes` uses the same formatting, conversions, exceptions and character-based
output size cap as `dumps`; its result equals `dumps(...).encode('utf-8')`.
The native renderer supplies bytes directly, avoiding an intermediate Python str.
Stream writers remain text writers.

## Strict JSON decoding

`strict_json=False` retains JSON5 syntax. With `strict_json=True`, all decoder
entry points validate JSON syntax before running any hooks. Only double-quoted
strings/keys, JSON escapes, JSON numbers and space/tab/CR/LF whitespace are
accepted. Comments, bare keys, single quotes, trailing commas, NaN/Infinity
literals, hexadecimal numbers, leading plus signs, leading/trailing decimal
points, JSON5 escapes/continuations and raw C0 string controls are rejected with
`JSON5DecodeError`. Raw U+2028/U+2029 are valid JSON string characters and do not
warn in this mode. Textual BOMs are rejected; binary encoding detection still
removes BOMs, as for the JSON5 decoder.

Strict mode also requires Unicode scalar values in input strings and keys:
reject isolated escaped surrogates, raw surrogate code points in Python text,
and mixed raw/escaped surrogate halves. Adjacent escaped high/low pairs combine
into one scalar and remain accepted. Validation completes before any hooks run.
This is an interoperability policy beyond JSON's escape grammar; see
[RFC 8259 §8.2](https://www.rfc-editor.org/rfc/rfc8259#section-8.2).
Default JSON5
retains its documented surrogate support. Hook replacement values are not subject
to additional string validation.

Duplicate-key policy, hooks, limits, arbitrary-size
integers and numeric overflow behavior remain shared. For
example `1e9999` is valid JSON syntax and converts to infinity by default.
`strict_json` is distinct from stdlib `json.loads(strict=...)`, which controls
raw string controls only.

## Decode types and hooks

| Native value | Default Python value |
| --- | --- |
| object / array / string | dict / list / str |
| decimal or hex integer | arbitrary-precision int |
| decimal with point/exponent | float |
| Infinity / -Infinity / NaN | corresponding float |
| true / false / null | True / False / None |

Numeric callbacks receive original token text for ordinary numbers:
`parse_int('+12')`, `parse_int('-0xFF')`, `parse_float('.5')`,
`parse_float('1.')`, `parse_float('1e2')`. The default hexadecimal conversion uses
base 16; a user-supplied int callback must handle hex explicitly. For example:

```python
def integer_token(token):
    base = 16 if token.lstrip('+-').lower().startswith('0x') else 10
    return int(token, base)
```

`parse_constant` receives canonical 'Infinity', '-Infinity' or 'NaN'; a leading
plus is removed and either NaN sign maps to 'NaN'. It is not called for booleans,
null or overflow of an ordinary decimal token. Limits and syntax are checked
before a numeric hook; hook return values are used without type coercion.

All document syntax is validated before any hooks run. Complete child values
before invoking an object's hook, bottom up, processing sibling values in source
order. If supplied,
object_pairs_hook receives a list of (decoded key, value) tuples in source order,
including duplicates, and takes precedence over object_hook. Otherwise build a
dict, then apply object_hook. Empty objects also trigger hooks. Duplicate rejection
runs before either object hook at the offending object; previously completed
child callbacks may already have run. Callbacks are not rolled back on failure.

Callbacks are synchronous. Reject coroutine functions as hook options. If a
callback returns an awaitable, raise TypeError (and close a freshly returned
coroutine to avoid an unawaited-coroutine warning). A hook may call cjson5 again.
The original callback exception must reach the caller without being disguised as
a syntax error. As with other Python coroutines, StopIteration escaping an async
call becomes RuntimeError with the original exception as its cause; synchronous
calls preserve StopIteration itself. Async entry points call hooks on the awaiting loop thread.

## Encoding and formatting

Supported values are dict, list, tuple, str, int, float, bool and None, including
ordinary subclasses with their base data semantics. Do not use an overridden
repr/str to encode numeric subclasses. Other mappings/iterables and custom types
require default unless `native_types=True` handles them as described below. The callback returns a supported value or raises TypeError;
cycle/depth checks include its replacement graph. Independently of container
cycle checking, cap a chain of consecutive default replacements at 512 and raise
RecursionError if it cannot resolve to a supported value. This prevents an
unsupported object returned unchanged by default from looping indefinitely.

Basic dict keys are str/int/float/bool/None. Convert booleans/null to their JSON
spellings and other numeric keys using the corresponding numeric text spelling;
keys are always strings in the document. allow_nan=False also rejects nonfinite
numeric keys. skipkeys=True only skips unsupported key types, not unsupported
values. sort_keys=True sorts retained original keys using Python comparison
before string conversion; incomparable mixed types raise TypeError. Escape-equivalent
or converted key collisions (including surrogate-pair spellings that decode to
the same key) are allowed by default; with
allow_duplicate_keys=False they raise ValueError before writing. Distinct Python
keys 1 and '1' demonstrate a possible conversion collision.

| Option | cjson5 policy |
| --- | --- |
| ensure_ascii | True escapes non-ASCII; False retains Unicode except required escapes, isolated surrogates and U+2028/U+2029. |
| indent | None: one line. Positive int: that many spaces per level. Zero/negative int: newlines only. String: use that indentation unit; only space/tab/CR/LF accepted. |
| separators | None: (', ', ': ') without indentation, (',', ': ') with indentation. Otherwise a two-str tuple with comma/colon respectively followed only by space/tab/CR/LF; invalid structural separators are rejected. |
| quote_keys | True always quotes; False emits a bare key only if it is a valid IdentifierName. With ensure_ascii=True, use valid identifier escapes or quote the key if no valid ASCII bare spelling exists. |
| quote_style | 'double' (default) or 'single', for string values and quoted keys. Escape the chosen delimiter. |
| trailing_commas | True emits one comma after the last member/item of each nonempty object/array, with or without indentation. Empty containers remain {} and []. |
| check_circular | True rejects active cycles with ValueError. False skips container identity checking but depth/replacement guards still reject unbounded traversal. |
| default | None raises TypeError on unsupported values; otherwise use callback replacement. Merely supplying a hook does not select Python traversal for supported sync graphs. |
| native_types | False preserves existing behavior. True converts exact datetime.datetime/date to ISO 8601 strings, exact uuid.UUID to lowercase hyphenated strings, and dataclass instances to field-name objects. |
| non_str_keys | False retains basic key handling. True additionally converts exact datetime/date/UUID keys to strings. It does not enable conversion of those types as values. |
| omit_microseconds | With native_types=True or non_str_keys=True, omit datetime fractional seconds without rounding. Does not alter timezone offset precision. |
| utc_z | With native_types=True or non_str_keys=True, spell a zero UTC offset as Z. Naive datetimes stay naive; nonzero offsets are preserved. |

Native conversions take precedence over `default` only when opted in. Subclasses
of datetime/date/UUID retain callback behavior. Dataclasses use field access
(including inherited fields and slots); nested values, shared references, cycles
and limits use the ordinary graph policy. Dataclass classes are unsupported.
Within each call, dataclass field names and field-kind filtering are snapshotted
on first use of each metadata mapping. That mapping is strongly owned for the
call, and each instance's field values are read when visited. Later calls take
fresh field definitions. This policy is shared by sync and async encoding.

Normal synchronous conversion traverses datetime/date/UUID values and dataclass
fields in the binding, without a per-record Python serialization callback or
replacement dict. Common service formatting also avoids the Python snapshot on
small calls. In 0.1.6 (tag `v0.1.6`), eligible synchronous
encoding continues the same compact traversal when a native value is encountered.
Properties, custom attribute access and tzinfo methods may execute Python.
Pending parents are shallow-snapshotted before those callbacks; children not yet
visited are read when visited. Owned conversion inputs may remain alive until
the graph copy finishes, so finalizer timing is not a per-value guarantee. Async calls retain cooperative traversal on the loop thread; sorting,
skipping and explicit limits retain the general snapshot where needed.

Basic non-string keys remain supported without an extra option. `non_str_keys`
adds only exact datetime/date/UUID keys. Formatting flags apply to those keys;
converted collisions follow `allow_duplicate_keys`, and supported extended keys
are retained with `skipkeys=True`. Sorting still compares retained original keys.
Default callbacks never convert dictionary keys.

Formatting restrictions intentionally prevent options from creating invalid
JSON5. Sorting is not canonicalization. Numeric output is decimal, floats retain
a point/exponent when necessary to distinguish floating values; NaN sign and
payload are not preserved. Hexadecimal input spelling and original quotes are
not retained. Adjacent high/low surrogate code points serialize as adjacent escapes, which the
decoder combines into one astral character, as with stdlib JSON; round trips do
not preserve that two-code-point representation. Isolated surrogates are preserved.
Output strings always escape C0 controls, even when input grammar
permits some literally. Exact exception message wording and float exponent layout
are not compatibility guarantees.

## Limits and errors

Limits apply to the core document graph before hooks can replace it (decode), and
to the expanded replacement graph (encode). They do not constrain arbitrary
allocations or time spent inside user callbacks.

| Option | Meaning |
| --- | --- |
| max_depth=512 | Nonnegative int. Scalar root depth 0; root container depth 1. A container beyond this depth raises JSON5LimitError. None is not accepted. |
| max_size=None | None disables this project cap. Nonnegative int: original byte length for binary input, character count for str input; output character count for encoding. Incrementally enforce reads and output growth, including whitespace/comments. |
| max_int_digits=None | None retains interpreter defaults. Positive int additionally caps integer magnitude digits excluding sign/base prefix, in the token's base. Applies before parse_int, and to integer values/keys on output. Respect the interpreter's active decimal limit as well; never raise it globally. |

Exceeding the active interpreter decimal digit cap also raises JSON5LimitError,
with limit_name='interpreter_int_digits'. If a smaller explicit project cap is
exceeded first, report max_int_digits. MemoryError can still occur below configured
caps. During encoding, the snapshot tracks a minimum output length. When this
already exceeds `max_size`, encoding stops before visiting further children or
invoking their `default` callbacks. The renderer checks exact output growth,
including escaping and indentation. Neither check limits total memory or CPU
use. No special float digit cap initially; input size can bound long float
lexemes. A custom parse_float can intentionally handle large exponents.

Public exceptions/warnings:

- JSON5DecodeError subclasses json.JSONDecodeError; JSONDecodeError is an alias
  to the same cjson5 class for familiar exception handling.
- JSON5LimitError subclasses ValueError and exposes limit_name, limit and observed;
  observed is the first amount known to exceed the limit, not necessarily total
  final size. Decode failures SHOULD also expose the source position if known.
- JSON5Warning subclasses UserWarning for raw Unicode separators in strings;
  warning instances carry doc/pos/lineno/colno for the first occurrence.
- Wrong arguments/protocols use TypeError; invalid options, disallowed nonfinite
  output, duplicate output keys and detected cycles use ValueError.

Decode error doc is the decoded source (after an encoding BOM is removed), pos is
a zero-based Python character index, and lineno/colno are one-based. CRLF counts
as one line break; CR, LF, U+2028 and U+2029 also advance lines. Columns count
characters, not visual tab stops. EOF errors use pos=len(doc); duplicate key errors
point to the second key's opening quote or first identifier character. Because
JSON5 recognizes more line separators, line numbers intentionally extend stdlib
JSON's convention. Warn once per document at the first raw separator inside a
string; warning filters can turn that warning into an exception.

For malformed binary encodings there is no exact decoded source. The error's
`doc` is diagnostic text decoded with replacement characters, and `pos` points
to the first malformed sequence in that representation, after BOM removal.
The original codec error in `__cause__` retains its encoding, byte buffer,
start/end offsets and reason; a codec may remove a BOM from that byte buffer.
Replacement decoding is used only to report errors, never to accept a document.
Exceptions raised by user hooks or stream I/O propagate unchanged, including
`UnicodeDecodeError`.

## Async execution and cancellation

Async calls use the running asyncio loop and its shared default executor. Native
parse/render releases the GIL; graph conversion, snapshots and synchronous hooks
run in cooperative batches in the awaiting task, retaining its contextvars.
There is no loop/executor creation during import or synchronous calls.

Cancellation propagates as CancelledError. No new hooks or I/O run after it is
observed. A native worker retains its source/arena/output and receives an atomic
stop signal; the coroutine need not wait for that worker to unwind. Its eventual
exception is retrieved. An external read/write already in flight may have effects;
a failed or cancelled dump is not transactional.

These are buffered, cooperatively responsive APIs, with no real-time latency or
constant-memory promise. Python sorting, hashing, numeric conversions, option
validation, mutable byte snapshots, final string joins, error-coordinate scans,
allocations and cleanup remain indivisible; synchronous user callbacks can block
the loop. Native allocations/reallocations can also delay cancellation. Measured
phase gaps and cancellation latency are in [development](development.md#m3-implementation).
Do not mutate input data or share a stream concurrently during a call.

## Usage

```python
import cjson5

settings = cjson5.loads("{port: +8080, tags: ['dev',],}")
text = cjson5.dumps(settings, indent=2, quote_keys=False,
                    trailing_commas=True)

async def parse_config(source_text):
    return await cjson5.aloads(source_text, allow_duplicate_keys=False,
                             max_size=1_000_000)
```

For an ordinary blocking file, explicit offloading is possible with
`await asyncio.to_thread(cjson5.load, fp)`. That adapter has worker-thread callback
semantics and cannot forcibly stop a blocking read on cancellation; it is distinct
from the native async stream API. Neither adapter nor async API makes a shared
file object safe for concurrent operations.
