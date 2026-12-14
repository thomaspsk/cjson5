# Development baseline and verification plan

This document separates the historical baseline at commit `a593e4a` from current
implementation and the proposed [requirements](../requirements.md).
Findings and M0 work were reviewed on 2026-12-14.

## M0 implementation

Setuptools is the authoritative extension build, with isolated build dependencies
in pyproject.toml. The extension is now `cjson5._core`, behind the `cjson5` Python
package. The unsafe rewriting prototype was replaced with a bounded,
Python-independent C++14 container parser, a flat node arena and a separate
binding with owned references and C++ exception translation. No main function or
Python headers enter the native core. CMake builds only the core and native tests.

This deliberately small implementation accepts dict/list trees with quoted,
unescaped keys, comments, ASCII JSON5 whitespace, U+FEFF/line separators between
tokens and trailing commas. It preserves decoded Unicode keys (including embedded
NUL and isolated surrogates), insertion order and last-wins duplicates. It checks
EOF and punctuation and uses explicit lengths throughout. Parsing and conversion
currently retain the GIL. The fixed depth limit is 512 containers.

This establishes M0 and the container foundation for M1, not JSON5 conformance.
Scalar values, key escapes, bare identifiers, complete Unicode grammar, binary
input, configurable limits, public errors/warnings and hooks remain M1 work.
`loads` raises NotImplementedError when it reaches recognized but unimplemented
constructs; malformed supported structure raises ValueError, and depth overflow
raises RecursionError. Full error classification and locations are M1 work.
`dumps` now raises NotImplementedError instead of returning placeholder text.
These temporary exceptions are an intentional API transition; the planned
signatures and exception classes remain in [api.md](api.md). No file or async
APIs are advertised as implemented.

Both existing fixture paths now resolve relative to the test file, and the object
fixture expectation matches `{'facePalm': [[], []]}`. Root discovery includes
explicit expected failures for scalar roots, identifier keys, bytes input (M1)
and encoder output (M2). Remove each marker as its feature lands. These four
examples are a visible backlog, not exhaustive coverage of missing features.

## Build and verification workflow

From the repository root, with a C++14 compiler and Python development headers:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -e .
.venv/bin/python -c 'import cjson5; from cjson5 import _core; print(cjson5.__file__); print(_core.__file__)'
.venv/bin/python -m unittest discover -s tests -v
cmake -S . -B /tmp/cjson5-native -DCMAKE_BUILD_TYPE=Debug
cmake --build /tmp/cjson5-native
ctest --test-dir /tmp/cjson5-native --output-on-failure
```

The editable import should resolve to `src/cjson5/__init__.py` and the built
`src/cjson5/_core` extension in this checkout. Remove any old top-level cjson5
extension artifacts from earlier builds if they shadow the facade. Do not use
`PYTHONPATH` to mask a failed extension build. No runtime dependencies are added.

Native bounds/lifetime checks, using a compiler with ASan/UBSan support:

```sh
clang++ -std=c++14 -Wall -Wextra -Werror -g -O1 -fsanitize=address,undefined -fno-omit-frame-pointer -Isrc/native src/native/parser.cpp tests/native/test_parser.cpp -o /tmp/cjson5-sanitized
/tmp/cjson5-sanitized
```

The native executable checks structural failures, every prefix of a sample,
depth boundaries, embedded NUL and 20,000 random inputs with seed 20261214.
This bounded smoke fuzz run is not sustained coverage-guided fuzzing or an
allocation-failure audit. Python tests also compare 100 seeded container trees
against stdlib json and exercise repeated error recovery and silent calls.

## M0 validation record

Validated locally on macOS arm64, CPython 3.12.8 and Apple clang 21.0.0.
The local environment used setuptools 84.2.1 and wheel 0.48.0. After fetching
these declared build dependencies, isolated editable installation and
`uv build --offline --cache-dir /tmp/cjson5-uv-cache --out-dir /tmp/cjson5-m0-dist`
both succeeded using the populated cache. The ordinary pip workflow above uses
the same setuptools backend and build requirements.

- Root discovery: 23 tests, comprising 19 passes and four expected failures for
  documented M1/M2 features. Confirmed the checkout's facade and `_core` imports.
- CMake/CTest: native core compiled without Python headers; native checks passed.
- ASan/UBSan: native checks, prefix truncations and 20,000 seeded fuzz cases passed
  without sanitizer diagnostics. Binding syntax also compiled with warnings
  treated as errors.
- Built an sdist and a wheel from that sdist. Installed the wheel without
  dependencies into a fresh environment and verified imports and container
  decoding using Python's isolated mode. This validates only the local runtime;
  the proposed distribution matrix remains M2 work.
- Local Markdown links and `git diff --check` passed. The host Python linker
  emitted duplicate-rpath warnings; builds and wheel smoke checks succeeded.

No performance or complete-conformance claims follow from these checks.

## Historical prototype baseline

| File | Observation |
| --- | --- |
| README.md (original) | Intended efficient C++ JSON5 parsing into Python objects; installation/development text was placeholder content. |
| setup.py | Version 0.1.0, one setuptools extension named cjson5; no isolated build configuration or support matrix. |
| CMakeLists.txt | C++14 executable with RUNNING_MAIN; independent of the setuptools build. |
| Pipfile | Historical Python 3.10.3 pin and setuptools dependency, not an established support policy. |
| src/cjson5.cpp | Partial character state machine; loads returns transformed str and prints it; dumps returns the literal 'potato'. Scalar value conversion is absent. |
| tests/test_cjson5.py | Ten unittest methods; object-return assertions conflict with current code; dumps only prints. Two fixture paths depend on the working directory. |
| tests/data/ | The object fixture contains facePalm: [[], []], but its test expects {}; the array fixture is empty. |
| LICENSE | CC0 1.0 Universal text. Preserve it; review licenses for any imported corpus/code separately. |

Native defects visible during inspection: Python objects are used in the
RUNNING_MAIN path despite Python.h being excluded; a PyObject struct is copied
onto a stack and its owning reference is not released; a state function has a
missing return path; native exceptions are not caught at the binding boundary;
repeated strlen creates avoidable rescanning; end-of-input validity is not
checked. Unicode, escapes, identifiers, scalar roots and primitive values need
substantial implementation. Existing fixtures are not a conformance suite.

## Historical documentation-pass checks

Host interpreter: Python 3.12.8.

```sh
python3 setup.py build_ext --build-temp /tmp/cjson5-requirements-build/temp --build-lib /tmp/cjson5-requirements-build/lib
clang++ -std=c++14 -DRUNNING_MAIN -fsyntax-only src/cjson5.cpp
```

The extension build stopped at ModuleNotFoundError: setuptools. This is an
environment prerequisite failure; it does not prove the extension compiles or
fails compilation. The C++ standalone syntax check failed with unknown PyObject /
PyDict_New and warned about a non-void function missing a return. No native runtime
tests were executed in that pass. The M0 workflow above supersedes these baseline
diagnostic commands.

## Implementation order

1. M0 (implemented): declared isolated build dependencies, local environment,
   separate core/binding/test dependencies, safe binding exception paths, corrected
   fixtures and root test discovery. Failing functional cases remain explicit.
2. M1 (next): extend tokenization, add Unicode tables, complete the explicit-stack
   parser, native value storage and Python conversion. Add limits, errors and
   hooks alongside their features. No claimed complete JSON5 support before the
   positive and negative grammar matrix passes.
3. M2: implement serializer/snapshotting, formatting, cycles, file protocols,
   typing and installable distributions. Validate a synchronous release candidate.
4. M3: add resumable conversion, GIL-free workers, async streams and cancellation;
   exercise responsiveness under large and adversarial inputs.
5. M4: profile, optimize and expand runtimes/platforms only with evidence.

Use `python -m unittest discover -s tests -v` from the repository root once the
extension is built and importable. Resolve fixtures relative to `__file__`.
Do not mask a broken native build by importing an unrelated installed cjson5.
Use the current workflow above; the historical commands are baseline evidence.

## Acceptance coverage

Each implemented feature should reference its requirement ID in test names,
comments or a small coverage index. Test semantics and failure behavior rather
than duplicating parser state transitions. The following examples are test vectors,
planned coverage beyond the initial M0 tests.

| Requirements | Representative acceptance cases |
| --- | --- |
| SYN-01/02, DEC-01/02 | Scalar true/null/string/number roots; mixed nested containers; comments before/after root; reject empty, comment-only, `{} []`, mismatched braces, missing commas/colons. |
| SYN-02, DEC-03 | Accept `[1,]`, `{a:1,}`; reject `[,]`, `[1,,]`, `{,}`, `{1:2}`, `undefined`, expressions and function syntax. |
| SYN-03 | Accept `$`, `_`, reserved words, non-ASCII letters, escaped identifiers and valid combining continuations; reject digit starts and escaped invalid start characters. Test ZWNJ/ZWJ positions. |
| SYN-04/08, DEC-09/10 | Both quote types; slash/quote/control escapes; malformed x/u sequences; identity escapes; reject decimal/octal escapes; LF/CR/CRLF/LS/PS continuations; astral surrogate pairs and lone surrogates; warning filters for raw LS/PS. |
| SYN-05, DEC-05/06 | +1, -0xFF, .5, 1., 1.e2, exponents, signed NaN/Infinity, huge ints, overflow/underflow and float -0; reject 01, 0b1, 0o7, 1_000, 1n, 0x and truncated exponents. |
| SYN-06/07 | All line comment endings including EOF, block endings, comment markers inside strings, all whitespace categories, repeated BOM whitespace; reject unterminated blocks and comments splitting tokens. |
| DEC-04/07 | Last-wins order, duplicates after escape decoding, rejection before object hook, ordered pairs hook with duplicates, hook precedence/bottom-up calls, exact numeric tokens, hook exceptions and recursive calls. |
| DEC-08/11 | UTF-8/16/32 with/without BOM, malformed bytes, multibyte chunk boundaries, NUL outside/inside strings, partial reads, reader exceptions and open stream ownership. |
| ENC-01–06/08 | Every type and option combination; finite float round trips; NaN-aware equality; non-string keys/collisions, mixed sort keys, Unicode quoting, default callbacks and unsupported values. Parse every generated output. |
| ENC-07/09 | Direct/indirect cycles including default replacements, repeated shared acyclic children, depth with cycle checking off, silent stdout/stderr, partial writes and writer failures. |
| ERR-01/02 | Precise character positions after multibyte and astral text; CRLF and Unicode line separators; EOF positions; subclass/alias behavior; callback, encoding and I/O exception identity. |
| SAFE-01–03 | Boundary at cap and cap+1 for depth/size/integer digits; hex and custom hooks cannot bypass configured caps; embedded NUL; allocation-failure cleanup, refcounts and sanitizers. |
| ASY-01–08 | Sync/async parity, coroutine behavior, hook thread/context, heartbeat progress, cancellation in every phase, backpressure, no new writes/hooks after cancellation, independent concurrent calls, surviving workers and cleanup. |
| DIST-01–03, QA-01 | Fresh wheel/sdist install/import on each supported runtime/platform; native core builds without Python; no missing sources, stubs or license; root test discovery. |

Round trips use string-keyed, acyclic supported values. Account for tuple->list,
non-string key coercion, custom hooks, nonfinite values and NaN inequality;
`loads(dumps(x)) == x` is not universal.

## Differential tests, fuzzing and benchmarks

Compare the strict-JSON subset with stdlib json. For JSON5 syntax, consult the
[official JavaScript implementation](https://github.com/json5/json5) and two
independent Python implementations:
[json5](https://github.com/dpranke/pyjson5) and
[pyjson5](https://pyjson5.k6i.de/en/latest/).
They are development references, not runtime dependencies. Their numeric ranges,
duplicate handling, diagnostics and formatting differ; no majority vote overrides
the grammar or this project's explicit policies. The json5 project's duplicate
key option is precedent for allow_duplicate_keys, not a standard requirement.

Pin external test corpus/reference versions and retain license/attribution before
vendoring. Include both accepted and rejected inputs, generated nested values,
random Unicode/byte sequences and truncated tokens. Run native fuzz entry points
under AddressSanitizer/UndefinedBehaviorSanitizer where supported, including error
paths and cancellation lifetimes. Use debug CPython/refcount checks when useful.
No crash, memory corruption, native UB or persistent leak is acceptable.

Record interpreter/compiler/OS/architecture, optimization flags, corpus sizes,
warmup and repeated timings. Separate tiny config latency, large arrays/objects,
numeric-heavy, string/Unicode-heavy, comment-heavy and adversarial/deep inputs.
Measure loads/dumps throughput, peak RSS, and async heartbeat gaps/cancellation
latency, including source conversion and Python materialization. Never turn
machine-specific timing thresholds into ordinary unit-test requirements.

For the initial async performance gate, demonstrate heartbeat progress through
large input parsing, output rendering and Python graph conversion independently,
then report maximum gaps rather than asserting a universal millisecond promise.
Callbacks that intentionally block must be identified separately. If a long
GIL-held phase starves the heartbeat, resolve or document that limitation before
advertising the async API; do not label offloading alone sufficient.
