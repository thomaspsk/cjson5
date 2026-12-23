# cjson5 requirements

Status: implemented through M0–M4. This document records the library scope and
requirement IDs. Current implementation and known limits are in
[development](docs/development.md); measurements are in
[performance](docs/performance.md).
MUST means a release requirement,
SHOULD means a preferred implementation with documented exceptions, and MAY means
optional scope. The milestone column identifies when a requirement becomes due.
Project API policies below are implemented defaults, not claims that JSON5
requires those policies. Deferred scope is recorded at the end.

## Purpose and scope

cjson5 is a Python library backed by C++ for converting JSON5 documents to
Python values and Python values to JSON5 text. Correctness, safe native execution,
clear errors, and a familiar Python interface take priority over speed claims.
Async support is optional for callers and must share the synchronous semantics.

The syntax baseline is [JSON5 1.0.0](https://spec.json5.org/), with lexical
productions inherited from [ECMAScript 5.1](https://262.ecma-international.org/5.1/).
The [official feature overview](https://json5.org/#summary-of-features) is a useful
introduction. The specification wins over another implementation's behavior.
Python API inspiration is the [stdlib json module](https://docs.python.org/3.14/library/json.html).
The detailed cjson5 contract is in [docs/api.md](docs/api.md).

Out of the first release: JavaScript execution, JSON Schema validation, JSONPath,
JSON Lines or multiple-document framing, comment-preserving edits, original
whitespace/quote preservation, a public C/C++ ABI, a CLI, and a pure Python fallback.
Reading and writing values does not preserve the source representation.

## Milestones

| Milestone | Deliverable |
| --- | --- |
| M0 | Reproducible extension build, reliable test discovery, prototype defects documented. |
| M1 | Full decoder syntax, Python conversions, hooks, diagnostics, and limits. |
| M2 | Encoder, file APIs, distribution metadata, synchronous release candidate. |
| M3 | Optional asyncio APIs, cancellation, concurrency and responsiveness validation. |
| M4 | Optimization supported by benchmarks; broader platform/runtime support. |

M1 and M2 are the synchronous MVP. M3 is required before advertising async support;
it does not have to delay an explicitly synchronous pre-release.

## Syntax coverage

The following compact checklist is sourced from the linked JSON5 and ES5 grammar;
project-specific conversion and rejection policies follow separately.

| ID | MUST support (M1) |
| --- | --- |
| SYN-01 | One complete value, including scalar roots; surrounding whitespace/comments. |
| SYN-02 | Objects/arrays, nesting, quoted keys, one trailing comma. |
| SYN-03 | ES5 IdentifierName keys, including escapes and Unicode categories. |
| SYN-04 | Both string quotes; standard escapes, `\xHH`, `\uHHHH`, `\v`, `\0`, identity escapes, line continuations. |
| SYN-05 | Decimal/exponent and signed hexadecimal numbers, leading/trailing decimal points, signed Infinity/NaN. |
| SYN-06 | Line and non-nesting block comments between tokens. |
| SYN-07 | JSON5 whitespace, including Unicode Zs and U+FEFF; all four line terminators. |
| SYN-08 | Raw U+2028/U+2029 in strings; escaped surrogate pairs. |

ES5 IdentifierName includes reserved words, `$`, `_`, letters, continuation digits,
combining marks and connector punctuation; U+200C/U+200D are continuation characters.
Validate escaped identifiers after decoding. Do not substitute Python
`str.isidentifier()` or an ASCII-only regular expression. ES5 string identity
escapes omit the backslash; decimal escape digits 1–9 are excluded, and a digit
cannot follow `\0`. Line continuation removes the backslash and line terminator,
including CRLF as a unit. See [ES5 §§7.6 and 7.8.4](https://262.ecma-international.org/5.1/#sec-7.6).

## Decoder policies

| ID | Requirement | Due |
| --- | --- | --- |
| DEC-01 | Return dict/list/str/int/float/bool/None, recursively; never rewritten JSON text. Preserve object insertion order. | M1 |
| DEC-02 | Reject empty/comment-only input, leftover tokens, missing punctuation, invalid escapes, incomplete tokens and unclosed containers/comments. Consume the entire document. | M1 |
| DEC-03 | Reject JavaScript expressions, undefined, array holes, numeric bare keys, binary/octal literals, leading decimal zeroes such as `01`, numeric separators, BigInt, template strings and nested block comments as an extension. Closing a block comment at the first `*/` is mandatory. | M1 |
| DEC-04 | Default duplicate handling: last value wins, first insertion position retained. `allow_duplicate_keys=False` rejects the second decoded key, including escape-equivalent spellings. Hooks cannot bypass this check. | M1 |
| DEC-05 | Preserve arbitrary-size integer values within configured/interpreter limits. Decimal and hex integer spellings produce int; decimal points/exponents produce float. Preserve floating negative zero; integer `-0` becomes 0. | M1 |
| DEC-06 | Default floating conversion uses Python-compatible binary64 behavior, including overflow to signed infinity and underflow; custom `parse_float` can retain precision. No locale-dependent conversion or silent integer truncation. | M1 |
| DEC-07 | Expose synchronous numeric/object hooks with the exact token and precedence rules in the API contract. Propagate callback exceptions unchanged. | M1 |
| DEC-08 | Accept str, bytes and bytearray. Decode binary input as UTF-8/16/32 with BOM/detection rules documented in the API. Reject malformed byte sequences with JSON5DecodeError, retaining UnicodeDecodeError as its cause. Never treat embedded NUL as end-of-input. | M1 |
| DEC-09 | Combine adjacent escaped high/low surrogate pairs into one Python character. Default JSON5 preserves isolated surrogates as Python code points; output must escape them. Strict JSON rejects surrogate code points in decoded input strings/keys before hooks. Do not normalize Unicode strings or keys. | M1/M4 |
| DEC-10 | Accept raw U+2028/U+2029; emit one `JSON5Warning` per document containing either in a string, with the first occurrence's location. Always escape them when encoding. | M1/M2 |
| DEC-12 | Opt-in strict_json=True validates JSON syntax and Unicode scalar string/key values before hooks, sharing conversion/limit policies across sync and async; default remains JSON5. | M4 |
| DEC-11 | `load` reads one remaining document from the current stream position, returns the decoded value and leaves the caller's stream open. It is not a record-framing API. | M2 |

DEC-03 is a strict JSON5 policy: no undocumented permissive mode. Literal control
characters inside strings must be judged by the JSON5 grammar, not by reusing
JSON's stricter control-character rule. In particular, raw LF/CR are invalid;
the explicitly permitted raw Unicode separators are handled by DEC-10.

## Encoder policies

| ID | Requirement | Due |
| --- | --- | --- |
| ENC-01 | `dumps` returns str; `dump` writes text and returns None. All successful output is valid JSON5. | M2 |
| ENC-02 | Handle dict, list, tuple, str, int, float, bool and None, with bool checked before int. Unsupported values use `default` or raise TypeError. No implicit datetime/Decimal/bytes/dataclass conversion. | M2 |
| ENC-03 | Default to quoted keys, double-quoted strings, no trailing comma, ASCII escapes, insertion order and stdlib-style spacing. Nonfinite floats are allowed by default. | M2 |
| ENC-04 | Provide familiar formatting/conversion options and explicit JSON5 options: quote_keys, quote_style and trailing_commas. Validate every option before emitting output. | M2 |
| ENC-05 | Convert basic non-string dict keys to strings; opt-in non_str_keys also converts exact datetime/date/UUID keys; skip unsupported key types only with skipkeys=True. Detect collisions after conversion when allow_duplicate_keys=False. | M2 |
| ENC-06 | Preserve finite float round trips and negative zero. Emit NaN/Infinity/-Infinity when permitted; allow_nan=False raises ValueError. Never emit Python repr syntax for data. | M2 |
| ENC-07 | Detect cycles by active ancestry, permitting repeated acyclic references. Guard depth even when check_circular=False. Unsupported values or unsafe recursion must never crash the interpreter. | M2 |
| ENC-08 | Escape required characters, all isolated surrogates, and U+2028/U+2029. Unquoted keys require the same identifier rules as the decoder. | M2 |
| ENC-10 | Opt-in native_types handles datetime/date/UUID and dataclass values, with normal sync dataclass traversal in the binding and per-call field-definition snapshots; omit_microseconds and utc_z control timestamp spelling without changing defaults. | M4 |
| ENC-11 | dumps_bytes returns UTF-8 bytes with the same formatting and character-based limits as dumps. | M4 |
| ENC-09 | No stdout/stderr output or implicit file flush/close. Stream and callback errors propagate. A failed dump may leave partial output; atomic file replacement is outside this API. | M2 |

With default formatting and `allow_nan=False`, successful output SHOULD also be
strict JSON. The opt-in strict_json parser mode enforces JSON syntax. JSON5's added syntax
does not imply serializers must choose it by default. A serializer must not emit
comments unless a future API explicitly defines how comments are supplied.

## Async policies

| ID | Requirement | Due |
| --- | --- | --- |
| ASY-01 | Provide explicit coroutine functions aloads/adumps/aload/adump. Keep synchronous functions synchronous; do not introduce a mode-dependent return type or call asyncio.run internally. | M3 |
| ASY-02 | Importing/using the synchronous API requires no event loop, optional third-party async package or background threads. Async support uses stdlib asyncio. | M3 |
| ASY-03 | Match sync options, values, warnings and error types. Run synchronous hooks/default callbacks on the awaiting task's event-loop thread with its context. Async callbacks are unsupported. | M3 |
| ASY-04 | Execute long native parsing/rendering with the GIL released in a worker; batch Python object construction/snapshotting with cooperative yields. A to_thread wrapper alone does not satisfy responsiveness. | M3 |
| ASY-05 | aload/adump use explicitly asynchronous text/binary readers and text writers respectively. Never silently invoke blocking file methods on the event loop. Preserve caller stream ownership. | M3 |
| ASY-06 | Await writes in order and respect writer backpressure. Check cancellation between reads, writes and conversion batches, and in native work. Never suppress CancelledError. | M3 |
| ASY-07 | After cancellation, schedule no more I/O or hooks. An in-flight external operation may already have effects; native workers must retain buffers until stopped. Clean up partial results. | M3 |
| ASY-08 | Isolate concurrent calls. No mutable process-global parser/output state or per-call unmanaged executor. Document that caller data/streams must not be concurrently mutated or shared unsafely. | M3 |

The design promises cooperative responsiveness, not real-time latency or automatic
parallel speedups. User callbacks and indivisible Python allocations/conversions
can delay the event loop. Full incremental parsing and bounded-total-memory
streaming are deferred; async file input may buffer the whole document.
See [architecture.md](architecture.md) for the GIL and lifetime model and
[Python's asyncio threading guidance](https://docs.python.org/3.14/library/asyncio-task.html#running-in-threads)
for why worker placement alone is insufficient.

## Safety, diagnostics and distribution

| ID | Requirement | Due |
| --- | --- | --- |
| ERR-01 | Syntax failures raise JSON5DecodeError, a subclass of json.JSONDecodeError, carrying msg/doc/pos/lineno/colno. Positions are decoded Python character indices, never UTF-8 byte offsets. | M1 |
| ERR-02 | Type/options errors use TypeError/ValueError; bad encodings use JSON5DecodeError with the original UnicodeDecodeError as cause; configured limits use JSON5LimitError; allocation failure uses MemoryError. Preserve OSError and user exceptions, including callback-raised UnicodeDecodeError. | M1/M2 |
| SAFE-01 | Use explicit lengths, checked arithmetic, bounded indexing, owned native resources and correct Python references. No C++ exception crosses the CPython ABI. | M0 onward |
| SAFE-02 | Support max_depth=512, max_size=None and max_int_digits=None on decode/encode. Units and failure boundaries are specified in the API. Always prevent native stack exhaustion. | M1/M2 |
| SAFE-03 | Respect active CPython decimal integer conversion limits by default; apply an explicit project digit cap to hexadecimal as well when requested. Never change interpreter-global limits. | M1/M2 |
| SAFE-04 | Expected parser work is linear in input plus conversion costs; avoid repeated whole-input scans/copies. Explicitly measure memory amplification. No unsubstantiated speed or memory claims. | M1 onward |
| DIST-01 | Target: GIL-enabled CPython 3.11–3.15 on Linux, macOS and Windows, using C++14. No promise of abi3, PyPy, free-threaded or subinterpreter support before validation. | M2 |
| DIST-02 | Add pyproject.toml with isolated builds; produce installable wheels and sdist. Include license, source, documentation, typing declarations and py.typed when a package facade exists. No runtime dependencies beyond stdlib. | M2 |
| DIST-03 | Choose one authoritative extension build configuration. Optional CMake native tests must compile without Python headers. Do not require CMake for ordinary pip installation unless the build decision is changed explicitly. | M0/M2 |
| QA-01 | Release gates include positive/negative syntax, API parity, hooks, limits, Unicode, round trips, fuzzing/sanitizers, packaging and (for M3) async tests. Track each requirement to coverage. | M1 onward |

## Implemented defaults and deferred scope

[API semantics](docs/api.md) own exact signatures and defaults. Changes to those
policies require an explicit compatibility decision and corresponding tests/docs.

| Area | Current decision | Deferred scope or maintenance |
| --- | --- | --- |
| Python floor | Metadata requires 3.11; CI is configured for GIL-enabled CPython 3.11–3.15. | Additional runtimes require validation before support claims. |
| Output style | JSON-compatible defaults with opt-in JSON5 formatting. | A change to defaults is an API decision. |
| Compatibility | Function-level familiarity, with documented deviations. | cls/JSONEncoder/JSONDecoder, raw_decode and iterencode. |
| Async scope | asyncio with cooperative conversion and cancellable native workers. | Trio/AnyIO, true streaming and process executors. |
| Size protection | Depth 512; other caps opt-in; interpreter protections retained. | Applications select limits using [measured input profiles](docs/performance.md#targets-and-input-profiles). |
| Unicode data | Unicode 15.0.0 category tables generated from CPython 3.12. | Update the pin and regenerate explicitly when upgrading. |
| Performance | Reproducible M4 measurements and workload-specific targets. | No universal latency, speed or memory guarantee. |
| Distribution | Setuptools extension plus Python facade; no runtime dependencies. | Publishing and platform availability follow [release evidence](docs/releasing.md#release-evidence). |

Historical milestone plans and their validation records are retained in
[the implementation archive](docs/history.md).

## Public release rollout

M0–M4 complete the implementation plan. Public PyPI distribution is now an
explicit project goal, tracked as R0–R4 in [the release runbook](docs/releasing.md):
repository readiness, portable artifacts, TestPyPI rehearsal, a public candidate,
then a stable 0.1 release after feedback. The first production stable release is
`0.1.1`; the `0.1.0` preparation remains TestPyPI-only after its rendered README
links failed validation. No additional runtime or API scope is implied.
`pyproject.toml` owns metadata/version; setuptools remains the build backend.
The initial wheel matrix and actual evidence are tracked separately from targets.
