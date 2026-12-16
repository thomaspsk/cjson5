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

The decoder moves its private UTF-32 buffer into the parsed document. Numeric
tokens and unescaped strings refer to ranges in that buffer. The scanner decodes
escapes in place within each token, keeping its write cursor behind unread input.
Offsets stay valid across document moves. The Python source remains unchanged
for diagnostics. The native buffer lives through conversion, including comments
and whitespace that no longer need scanning.

The parser uses an explicit stack with a configurable depth ceiling (512 by
default). It appends each scalar when read and each container when closed.
Each node carries its source position, text length or child count, and optional
key position and length. This postorder layout lets both converters replace
the last N completed values with their parent in source order. The synchronous
converter owns references with RAII. Native parsing releases the GIL through
an exception-safe thread-state guard. Synchronous input copying and Python
materialization retain the GIL. Synchronous hooks execute on the calling thread.

With duplicates allowed, no hooks and no explicit
integer digit limit, it inserts members directly into Python dictionaries in
source order. It also uses CPython conversions for floats and integer tokens
up to 64 characters, safely below the interpreter's minimum digit limit. The
Python policy handles longer integers, nonfinite literals and warnings. Custom
policies and cooperative async conversion retain the general conversion path.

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
floats, booleans and None directly into the native arena. It uses CPython's
numeric representations and an explicit traversal stack. The call arguments
keep the input alive while the binding holds the GIL. The traversal uses no
user callbacks. Only active ancestors count as cycles.

Sorting, duplicate rejection, a default callback, max_size or max_int_digits
select the general snapshot from the start. A cycle, depth violation, large
integer, nonfinite float, subclass or unsupported value discards the attempted
copy and restarts with the general policy, including its original error order.
Allocation and Python API errors propagate immediately. A late fallback can
therefore cost an extra traversal of the supported prefix.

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

The binding copies the general snapshot into native storage. Both paths release
the GIL only for native validation and rendering. The renderer validates the
forward tree and uses
an explicit stack, shared identifier tables and checked output growth, including
indentation multiplication. Scalar lexemes are checked with the native parser.
On the general path the Python snapshot and native arena coexist during rendering.
Graph traversal, number conversions, copying and Python str construction retain the GIL.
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
input -> validate/snapshot -> decode bytes -> owned Unicode source
      -> lexer/parser -> native arena -> Python conversion + hooks -> result
```

Encode pipeline:

```text
Python value -> validated options -> direct copy or general snapshot -> native arena
             -> native renderer -> Python str -> optional stream writer
```

The decoder and encoder use separate storage. Encoder snapshots own individual
strings and forward child indexes. Native round-trip tests and storage accounting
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

The synchronous path completes the same pipeline inline, releasing the GIL during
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
