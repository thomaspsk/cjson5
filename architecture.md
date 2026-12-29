# cjson5 architecture

Status: synchronous and asyncio APIs implemented through M4.
`src/native/parser.*` contains the explicit-stack lexer/parser and complete flat
decoder arena; `unicode.hpp` holds
shared generated category tables. `src/native/python.cpp` converts arena values
and dispatches per-call policy callbacks to the Python facade.
`src/cjson5/_encoder.py` validates encoder options and selects how to snapshot
Python graphs. The binding copies common synchronous inputs directly and
`src/native/encoder.*` renders owned native values. `src/cjson5/_async.py`
orchestrates cooperative conversion, async streams and shared-executor workers;
`src/native/async.cpp` exposes bounded transfers into per-call native capsules.
Requirements live in
[requirements.md](requirements.md), public behavior in [docs/api.md](docs/api.md),
and validation records in [docs/development.md](docs/development.md).

## Design direction

Parse JSON5 directly into a native representation, then construct Python values.
Do not use comment stripping plus JSON rewriting as the production parser:
rewriting complicates source locations, numeric hooks and Unicode correctness.
A distinct native phase permits GIL-free work and reuse by synchronous and async
entry points. It costs additional memory; measure that cost before optimizing.

Use a C++14 core independent of Python and a thin CPython binding with a Python
package facade. Keep `import cjson5` and the public function names. The
extension is `cjson5._core`; remove identified stale top-level extension artifacts
during development so imports cannot silently bypass the facade.
The facade should own keyword validation, stream orchestration and asyncio.
The core must still validate internal invariants at its boundary.

When decoding needs a private input buffer, it moves that buffer into the parsed
document. Numeric tokens and unescaped strings refer to source ranges. The scanner
decodes escapes in place within each token, keeping its write cursor behind unread input.
Offsets stay valid across document moves. The Python source remains unchanged
for diagnostics. When the scanner decodes escapes, the native buffer stays
alive through conversion.

The parser uses an explicit stack with a configurable depth ceiling (512 by
default). Native parsing of more than 4,096 characters releases the GIL through
an exception-safe thread-state guard. Bounded smaller synchronous scans retain
it to avoid thread-state handoff overhead. Synchronous input copying and Python conversion retain the GIL. The
binding owns references with RAII and runs hooks on the calling thread.

Default synchronous decoding uses compact storage when duplicates are allowed,
there are no hooks or explicit integer digit limit, and the input has fewer
than 2²⁹ characters. Latin-1 input uses one byte per character, BMP input uses two, and other input
uses four. Escapes that exceed the selected width request a wider native-only
retry from unchanged input, before Python conversion or callbacks. Surrogate
pairs combine only when both halves are adjacent escaped sequences. The parser records containers before their children,
fills in each child count at close and stores keys immediately before values.
The binding attaches completed values to their parents in order. Only open
containers stay on the stack. Each Python list gets exactly the number of
slots the parser counted. The binding initializes them with `None` before
converting children, so reentrant Python code cannot see uninitialized slots.
Each completed child replaces its placeholder in source order.
A 64-slot cache per call reuses short keys and, on the ASCII path, short string
values. Wider documents with at least 64 entries use a separate short-value cache
that admits values on their second occurrence, keeping unique values from
evicting keys. Both caches compare complete decoded spans; collisions replace
one slot and no string identity is promised across calls. After 64 probes,
low-reuse value workloads discard that cache. A bounded lookahead after a narrow
retry can skip BMP allocation for early astral escapes; it chooses storage only
and never changes grammar validation.

Version **0.1.9** (tag `v0.1.9`) constructs multi-character
ASCII strings with `PyUnicode_New` and copies their validated spans directly.
In 0.1.9 this proof was supplied only for a complete, unescaped source known to be ASCII:
binary normalization validates bytes, and Python's ASCII flag validates text.
Escaped/Latin-1/wider documents keep the width-checking constructors; empty and
single-character strings retain CPython's reuse. Span bounds, per-call caches,
owned input, GIL-held object construction and initialized list slots remain intact.
Object keys, intervening trivia, colon and value are consumed as one parser
production, with the same EOF checks and source/cancellation accounting.

Planned **0.1.11** (tag `v0.1.11`, unpublished) also records whether every
decoded string/key escape in one-byte compact storage remains ASCII. Only an
independently proven ASCII source plus that parser proof enables direct ASCII
construction for escaped documents. Non-ASCII escapes in quoted or bare keys
disable the proof just as value escapes do; Latin-1/wider input keeps the checked
constructors. No callback, ownership or GIL boundary changes.

The shared native parser selects a JSON5 or strict-JSON template instance once
per parse, across compact, general and async paths. The grammar implementation
is shared; mode checks fold out of its inner scanner loops. It restricts scanner productions without rewriting input
or delegating to a second parser. The one-byte scanner finds string closing quotes
with memchr and checks raw control characters in a vectorizable pass, retaining
explicit lengths and source positions. Unescaped wide documents use vectorizable
control-character checks. Planned 0.1.11 checks plain runs within escaped strings
in bounded 32-unit blocks, then uses the scalar scanner for flagged blocks and
tails. Quotes, backslashes, controls, strict surrogates and JSON5 separators flag
a block, preserving error/warning order. A flagged block is consumed before
another lookahead. Lookahead starts only after a scalar pass leaves the read/write
gap unchanged, so short strings and dense escapes stay on the scalar scanner.
Overlapping in-place compaction
uses memmove; the original Python source stays unchanged. Cancellation polling
continues between blocks. The established unescaped wide path remains in place.

For default synchronous binary input the binding detects UTF-8/16/32 using the
same BOM and leading-NUL precedence as `json.detect_encoding`. Ordinary ASCII
UTF-8 needs no intermediate Python string or codec lookup. Other input is decoded
strictly by CPython before parsing. Source codec failures are wrapped as
JSON5DecodeError with replacement-text character coordinates and the original
UnicodeDecodeError as cause. Wrapping occurs only during normalization, before
policy construction or parsing; user callback/I/O exceptions remain unchanged.
UTF-8 BOM removal in a codec's error buffer is accounted for when locating the
failure. Mutable buffers are copied by the facade first. The compact parser
borrows immutable unescaped Latin-1 input during parsing and conversion, avoiding
a full native source copy. The native entry checks that the source has no
backslashes before using this read-only path. Escaped documents retain an owned
native source for in-place unescaping. Call arguments and owned normalized text
keep the input alive, including on failure. Source offsets remain Python character indices.
Syntax, depth and integer limit errors still carry decoded text.

Released **0.1.10** (tag `v0.1.10`) also checks
strict-mode string/key scalars in the shared scanner. Unpaired escapes are
rejected after attempted adjacent escaped-pair combination and before a width
retry. Raw surrogate code points are rejected in both the unescaped wide scan
and scalar escape scan. JSON5 instantiations retain their surrogate policy;
all strict input validation still precedes Python hooks, including async workers.

The default synchronous entry points use vectorcall rather than packing/parsing
the full option tuple. The decoder creates its Python policy only on the first
warning, constant or long-integer event; ordinary values need no closure. Custom
hooks retain the existing policy setup and calling-thread behavior.

Larger inputs, custom policies and async decoding use the general UTF-32
representation. Each value carries its key range, if any. Containers follow
their children, so the converter replaces the last N values with their parent.

Without custom policies the binding reads decimal integers up to 18 digits
directly. For plain decimals with at most 15 digits, it can divide two exact
binary64 operands once under round-to-nearest. Other floats and integer tokens
up to 64 characters use CPython conversion. The Python policy handles longer
integers, nonfinite literals and warnings. Numeric hooks receive the original
token spelling.

The facade owns public exception/warning types, byte decoding, option validation,
numeric policies and object hooks. The private binding receives the policy and
exception types per call, avoiding module-owned Python references and mutable
process globals. Its single-phase module setup does not establish subinterpreter
or free-threaded support. A separate lexer translation unit is unnecessary for
the current implementation; the native scanner and parser share one cursor.

Unicode tables are derived from CPython 3.12's Unicode 15.0.0 database by
`tools/generate_unicode.py`. Identifier start uses Lu/Ll/Lt/Lm/Lo/Nl plus `$`/`_`;
continuation adds Mn/Mc/Nd/Pc and U+200C/U+200D. Whitespace uses Zs plus the
explicit JSON5 whitespace and line terminators. These are category rules, not
Python's identifier normalization or Other_ID_Start/Other_ID_Continue additions.

For synchronous encoding the binding first tries to copy exact built-in dicts
with exact str keys, lists, tuples, strings, signed 64-bit integers, finite
floats, booleans and None into a flat sequence in output order. Each token
holds its kind and one value, such as a container's child count or a string's
length. The encoder packs a tag and a signed 24-bit value into each entry.
The lowest 24-bit value marks the next full-width value in a separate array.
This preserves large integers, decimal coefficients, counts and lengths.
Keys immediately precede their values. ASCII keys and strings of any length
share a byte buffer. Other strings and fallback float spellings
share a UTF-32 buffer. All buffers belong to the call. Signed integers
stay numeric until rendering, which converts their unsigned magnitudes to
decimal, including the minimum signed value. The call arguments
keep the input alive while the binding holds the GIL. The traversal uses no
user callbacks. Only active ancestors count as cycles. It checks the first
16 levels on the traversal stack and indexes deeper ancestors in a hash set.

For exact built-in floats the compact snapshot stores a numeric coefficient,
decimal place count and sign for either zero or a binary64 magnitude in
`[2^-8, 2^53)`. This range stays within Python's fixed notation and permits
exact digit extraction with 64-bit integer arithmetic. The binding calls the
native conversion during traversal. It generates digits from the exact binary
fraction until the nearest decimal rounds back to the source, breaking ties
to even. Powers of two have asymmetric spacing, so the converter uses their
exact terminating expansion. The renderer writes the digits directly and
retains a fractional part for whole floats, including `-0.0`.

Other finite magnitudes use CPython's spelling for that value. The compact
snapshot can mix numeric and text tokens. The general snapshot, including
float keys and the async encoder, keeps Python's numeric policy.

Sorting, duplicate rejection, max_size or max_int_digits select the general
snapshot from the start. A default callback no longer disables compact storage.
Version **0.1.6** (tag `v0.1.6`) uses one compact frame
traversal for eligible synchronous configurations. Conversion policy and native
type configuration are created lazily at the first value/key needing them;
the existing token prefix is retained. Plain graphs need no conversion policy.
Dictionary keys are checked before children. Before any policy setup, descriptor,
custom attribute access, timezone method or default callback, the walk owns the
current value and all active containers, then copies their remaining slots into
C++ vectors using base container APIs. This protection performs no Python
allocations or decrefs. Borrowed dictionary cursors are replaced with owned
pending slots, preserving sparse-table iteration positions.

Only pending ancestors need snapshots; future containers keep the compact
traversal until a callback requires protection. Exact date and naive/UTC datetime
formatting uses fields without callbacks. Normal UUID member access also stays
on that path, but the binding checks the actual type's attribute-dispatch slot
and member descriptor on every value. Properties and changed attribute dispatch
still execute normally with pending values protected. Owned snapshots and
replacement inputs remain alive until the whole graph is copied, so finalizers
cannot invalidate later borrowed frames. Rendering receives only owned native
buffers. Default replacements retain active-ancestor, depth and replacement-chain
checks without restarting traversal. Sorting, skipping, duplicate rejection and
explicit output/digit limits retain the general policy where needed.
Opt-in exact datetime/date formatting reads CPython fields in the binding and
uses a bounded, minimum-width decimal writer. Custom tzinfo methods run with
the GIL held for each visited datetime. One strongly owned, last-used exact
`datetime.timezone` object and its date-independent offset are cached per
traversal; custom timezone results are never cached. Attribute names are
owned by the per-call configuration and validated before native field access.
UUID integers are converted to exact base ints, exported into a checked 16-byte
buffer and written as 36 ASCII characters without a Python hex string. CPython
3.14+ uses the public native-byte export; older supported versions use a checked
upper 64-bit shift and lower 64-bit mask through public APIs. Generated native
strings share the ASCII byte buffer at every length. Dataclass fields are traversed directly in the
binding. Each call owns a metadata
cache, keyed by the actual fields mapping and holding strong mapping/name refs.
Names and field-kind filtering are snapshotted once per mapping; values are read
per instance. The cooperative Python snapshot follows the same cache policy.
Extended datetime/date/UUID keys use the native string conversion before child
callbacks. The native walk owns shallow parent snapshots before any descriptor
or custom tzinfo method can reenter Python. Datetime C API layout validation
uses a per-call capsule
pointer, without initializing process-global binding state. Allocation and
Python API errors propagate immediately; conversion errors never replay callbacks.
The default no-option exact-builtins entry remains a separate callback-free
optimization. Its unsupported values fall through to the configured traversal.


The general snapshot uses a shared resumable generator, an explicit task stack, strong
references for active ancestry, and per-container shallow copies collected with
base container iterators. M3 batches that collection and traversal; sync drains
the same generator inline. Supported subclasses use their base data; default callbacks run synchronously on the caller
thread. Converted keys, collisions, sorting, numeric policies, cycles, depth and
replacement chains are handled before rendering. Integer magnitude caps are
checked before decimal conversion without changing interpreter settings.
With an output size cap, the snapshot reserves at least one character per
retained child as it collects a container. It counts delimiters, separators,
keys and scalar lengths as they become known, limiting expansion of shared
subgraphs before native transfer. Escapes and indentation can add more.

The binding copies the general snapshot into native storage. General nodes use
indexed deque blocks to avoid relocating the entire arena during growth of
expanded graphs. Both paths release the GIL only for native validation and
rendering. The general renderer validates the forward tree. The built-in
renderer consumes child counts and text lengths, checking bounds and requiring
each buffer to end exactly with the root value. Both use explicit stacks,
shared identifier tables and checked output growth, including indentation
multiplication. Scalar text reuses the parser's scanner. The built-in path
reuses one scratch string to validate fallback float spellings.
Version **0.1.7** (tag `v0.1.7`) prevalidates a conservative
output budget for compact, quoted-key builtin rendering with short separators.
The budget allows six output units per ASCII byte, twelve per wide character
and sixty-four per token for numeric spelling, delimiters, quotes and separators.
Division and subtraction prove both the configured character cap and native
storage cap without overflowing. Since this byte/unit bound also bounds logical
characters, a successful proof removes repeated per-write accounting. Pretty,
bare-key and longer-separator formats, and caps that cannot be proved, keep the
checked renderer. Token kinds, text lengths, payloads and final buffer consumption
are still validated in both modes.

The prevalidated UTF-8 writer keeps std::string storage initialized up to its
writable extent and tracks the produced prefix separately. Checked geometric
growth precedes every direct write; finish shrinks to the prefix and moves the
string without copying the complete output again. ASCII validation and copying
can share one pass; only safe spelling commits the tentative suffix. Escaping
retries from the same produced prefix. The cooperative general
renderer retains its storage/cancellation policy. All of this runs only over
owned native buffers, after Python traversal and callback protection finish.

Version **0.1.8** (tag `v0.1.8`) tracks a non-ASCII source-width
hint while copying compact strings. Owned token/text arenas and callback
protection are unchanged. For `ensure_ascii=False` text results, the binding
selects an owned native output buffer with one, two or four bytes per Unicode
character. The native core validates width independently of the hint. Escaping
can reduce the actual returned Python string's width. Astral values use four-byte
units; the BMP transport never encodes a surrogate pair as two characters.
Python string construction uses the existing width-specific boundary helpers
after native rendering returns and the GIL is restored. No Python object buffer
is accessed while detached. ASCII-only and byte results retain UTF-8 transport;
general snapshots and cooperative async rendering keep their existing policy.

The initialized prefix writer is shared across native unit widths. Safe native
fields validate and copy together; controls, delimiters, backslashes, surrogates
and Unicode separators retain the shared escaper. Storage grows within each
string type's native maximum; output caps still count characters. Native BMP and
astral output also widens ASCII regions of the graph, which can increase peak
storage. [Measurements](docs/benchmarking.md#018-unicode-encoding) separate the
conversion savings from that memory tradeoff.

For larger built-in graphs the renderer estimates an initial output capacity
from the number of entries and the lengths of the text buffers. It reserves
at most 8 MiB up front. The buffer can grow as needed, subject to the usual
character limit.

Outside the compact native-width text route, synchronous rendering normally
uses UTF-8. The binding decodes it strictly to produce a Python str, or returns
bytes directly for dumps_bytes. With ASCII escaping disabled, general text
snapshots use UTF-32 for a non-ASCII field of at least 65,536 characters. Compact
non-ASCII text uses the width-specific route above regardless of field length.
The async worker retains UTF-32 output for its existing
bounded character transfers. Both instantiate the same formatting logic,
including surrogate escaping, cancellation checks and character-based size
limits. Quoted ASCII fields up to 32 characters are checked and copied in
one pass when no escaping is needed. Longer ASCII fields use bounded,
vectorizable escape checks and bulk byte copies for unescaped runs, with
scalar escaping for chunks containing special characters. Bare ASCII keys
share the Unicode identifier rules. Other fields use the full escape rules.
Unescaped string runs and Unicode escapes are appended in batches.
On the general path the Python snapshot and native arena coexist during rendering.
Graph traversal, number conversions, copying and Python str construction retain the GIL.

Synchronous built-in rendering also avoids a GIL handoff for bounded small work:
at most 64 tokens and 4,096 stored text characters, without pretty printing and
with separators of at most four characters each. Larger or general snapshot
rendering releases the GIL as before. These thresholds are implementation details;
synchronous calls still occupy their caller and async worker behavior is unchanged.

The synchronous path does not yield cooperatively. `load`/`dump` buffer complete
documents, then
perform synchronous 64 Ki-unit I/O with explicit short-write retries. Setuptools
is the only extension build configuration; CMake tests the independent core.

Current source layout:

```text
src/cjson5/                Python facade, async orchestration, snapshots and typing
src/native/parser.*       scanner, explicit parser stack and decoder arena
src/native/unicode.hpp    generated identifier and whitespace category tables
src/native/encoder.*      native value validation and JSON5 rendering
src/native/python.cpp     CPython entry points, references and sync conversion
src/native/async.cpp      per-call native jobs, cancellation and bounded transfers
tests/                    Python semantic and integration tests
tests/native/             independent core checks and seeded fuzz cases
benchmarks/               reproducible workloads, measurements and reports
```

For public distribution, `pyproject.toml` owns metadata, version and wheel
selection. `setup.py` retains only native extension/compiler configuration.
Release wheels are built from one sdist; an immutable artifact bundle records
the source commit and file hashes. TestPyPI rehearsal and production promotion
use that same bundle through a separate OIDC-enabled publishing job. See
[the release runbook](docs/releasing.md).

## Data flow and state

Decode pipeline:

```text
input -> validate/snapshot -> detect encoding -> owned Latin-1/BMP/UTF-32 source
      -> lexer/parser -> native arena -> Python conversion + hooks -> result
```

Encode pipeline:

```text
Python value -> validated options -> built-in token sequence or general snapshot
             -> native renderer -> Python str -> optional stream writer
```

The decoder and encoder use separate storage. General encoder snapshots own
individual strings and forward child indexes. Native round-trip tests and storage accounting
can expand a parsed document into an encoder snapshot. Python decoding never
needs this expansion. Preserve duplicate members until conversion policy is applied. Preserve
original numeric spelling and source positions for hooks and errors. Do not
pre-convert all numbers to double. Keep strings capable of representing isolated
surrogates without passing them through strict UTF-8 encoding.

Use owned Unicode code points or an equally precise representation with an index
map to Python character positions. UTF-8 bytes, UTF-16 code units and Python
character indices are different coordinate systems. The implementation must not
assume they are interchangeable. Unicode tables are generated, versioned and
shared by key validation and output formatting.

Each parse/render call owns its options, source, arena, stack, error and cancel
state. Prefer explicit stacks for nesting. A token must either advance the
cursor, complete a production or fail; every EOF state is validated. Comments
are trivia accepted only at token boundaries. String/comment contents must never
be interpreted as structural punctuation. No `strlen` on parser input.

## CPython ownership and errors

Use RAII for owned Python references and native allocations. Store `PyObject*`
with explicit borrowed/new-reference semantics; never copy a `PyObject` struct.
Container assembly, insertion, hook calls and error creation require an attached
Python thread state and the GIL on supported builds. No Python C API access is
allowed in detached native work. See
[CPython thread-state guidance](https://docs.python.org/3.14/c-api/threads.html).

Bindings translate syntax/limit errors to public exceptions, `std::bad_alloc`
to MemoryError and unexpected native failures to a Python exception. Preserve
already-set Python errors and user callback exceptions. Return NULL only with an
exception set. Release all partially constructed objects on every error path.
The facade passes exception types/policies per call; capsules own native-only
state and contain no Python references. Avoid mutable process globals.
Multi-phase initialization is a future option; do not advertise
subinterpreter/free-threaded safety without the corresponding audits and tests.

Release the GIL only after input and options are safely owned. Mutable bytearray
input must be copied before detaching; native workers never borrow writable
Python buffers. Do not share a live Python container graph with a native renderer.
Reentrant calls from hooks get fresh state and must not corrupt the outer call.

## Sync and async execution

The synchronous path completes the same pipeline inline, releasing the GIL for larger
native-only phases. Python hooks run in the calling thread. The async facade uses
the running loop and a shared executor (initially asyncio's default executor),
with no new event loop or executor per call.

For aloads, validate input and make owned source state, run native parse in a
worker with the GIL released, then build Python values in resumable batches on
the loop thread. For adumps, snapshot the Python graph in resumable batches on
the loop thread, then render the immutable snapshot in a native worker. Propagate
contextvars to worker orchestration. User hooks run in the awaiting task on the
loop thread and remain synchronous;
awaiting from a hook is not supported. Object and numeric policies are shared
with sync; object assembly policies and snapshots have resumable steps.

The async implementation yields after 256 conversion/snapshot work items
(nodes, edges or policy steps) or 64 Ki code points copied, whichever comes first.
Binary decoding uses incremental stdlib codecs over 64 Ki-byte chunks, preserving
UTF boundary state; invalid input is decoded once with the full buffer to retain
UnicodeDecodeError metadata. Native strings/keys cross the binding in bounded
chunks, and container assembly yields between edges rather than constructing a
whole wide container in one C API call. Native cancellation checks occur every
64 Ki source/output units and every 256 nodes, including long comments/strings. These are tunable implementation budgets, not public latency claims.
Remaining indivisible work includes Python sorting/hashing/numeric conversions,
format-option validation, mutable input snapshots, final joins, error locations,
allocations and cleanup. Native allocations/reallocations are not interruptible.
The [M3 record](docs/development.md#m3-implementation) measures phase progress,
maximum gaps and cancellation rather than inferring responsiveness from offloading.

Caller-owned graphs must remain unmodified until a sync call returns or an async
call finishes. The async encoder snapshot is not an atomic snapshot of concurrent
mutations; document this rather than implying locks protect caller data. Custom
default return values are subject to the same cycle, depth and type checks.

## Cancellation and I/O lifetime

Use a native cancellation token whose ownership outlives executor submission.
Catch task cancellation only to signal native work and arrange cleanup, then
re-raise CancelledError. Cancelling an asyncio Future does not forcibly stop its
thread. The worker retains owned source/arena/output until it observes the token;
do not free those resources when the coroutine exits. A done callback retrieves
eventual worker exceptions. Capsule destruction frees
native-only buffers with the GIL detached. An atomic busy guard rejects private
concurrent reads/mutations of a job; only its cancellation flag may race with a
worker. No Python reference or live caller graph is accessed by detached code.

No hooks or new stream reads/writes run after cancellation is observed. The library
cannot undo a write or cancel arbitrary external I/O already in progress. Do not
shield a whole dump and silently continue writing after the caller cancels.
An incomplete dump is not transactional.

aload reads chunks and enforces the input cap before adding more buffered content.
adump finishes serialization, then writes chunks sequentially with backpressure.
Buffering is explicit: neither API claims constant memory or incremental parsing.
Only async stream methods are supported by these functions; callers can explicitly
offload synchronous load/dump when working with ordinary files. Never close or
flush caller streams. Optional writer drain is awaited as defined in the API.

## Build and performance decisions

Retain C++14 as the minimum until a concrete feature justifies changing it.
Setuptools is the extension build authority, with pyproject.toml for build isolation. CMake may build the independent core and native tests; it must not
diverge into a second Python packaging definition. Keep `main` in a test/driver
translation unit, not the Python extension source.

Time and memory include source decoding, intermediate storage, Python object
construction, callbacks and output conversion. Benchmark these phases separately
and end to end. A native arena may temporarily coexist with both input and output;
there is no zero-copy or low-memory promise. Sorting is O(k log k), and Python
numeric conversions/hooks may dominate parser time. Apply optimizations only
after conformance and failure cleanup are covered. SIMD and constructing Python
objects during parsing would require separate experiments.

M4's [performance suite](docs/performance.md) records end-to-end samples, phase
heartbeats/cancellation and separate native capacity/Python graph estimates.
Profiling identified per-integer encoder cap sorting: snapshotting now selects
the stricter cap directly, retaining project precedence on ties and reading the
active interpreter cap for every integer. It does not cache interpreter-global
state or change conversion batches, native storage or the GIL model.
