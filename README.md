# cjson5

cjson5 is a C++ extension for reading and writing
[JSON5](https://spec.json5.org/) from Python. The synchronous interface follows the
familiar `loads`, `load`, `dumps` and `dump` pattern. M3 adds the explicit asyncio counterparts `aloads`, `aload`, `adumps` and `adump`.

M1 implements synchronous `loads` for JSON5 1.0 syntax: scalar and container
values, Unicode identifier keys, escapes, comments, trailing commas and JSON5
numbers. It accepts str/bytes/bytearray and provides numeric/object hooks,
duplicate-key controls, character-based diagnostics and configurable limits.
Native parsing releases the GIL; Python conversion and hooks run on the caller's
thread. Unicode categories are pinned to Unicode 15.0.0.

```python
import cjson5

settings = cjson5.loads("{port: +8080, tags: ['dev',],}")
# {'port': 8080, 'tags': ['dev']}
text = cjson5.dumps(settings, indent=2, quote_keys=False, trailing_commas=True)
```

M2 implements `dumps`/`dump`, supported Python values and default callbacks,
JSON-compatible output defaults, and opt-in JSON5 quoting, bare keys and trailing
commas. `load` reads one remaining document; `dump` writes text, handles short
writes and leaves the stream open. Native rendering releases the GIL after
Python snapshotting. Both file APIs buffer complete documents; size caps do not
bound peak memory. See the [API](docs/api.md) for formatting, limits and protocols.

Version `0.1.0rc1` is a reviewable release candidate; packages are not
published by this work. The proposed target is GIL-enabled CPython 3.11–3.14 on
Linux, macOS and Windows; [development](docs/development.md#m2-implementation)
records validation evidence and remaining limits. Free-threaded builds, PyPy,
and subinterpreters are not advertised.

## Local development

Use a virtual environment with a C++14 compiler available:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -e .
.venv/bin/python -c 'import cjson5; from cjson5 import _core; print(cjson5.__file__); print(_core.__file__)'
.venv/bin/python -m unittest discover -s tests -v
```

Setuptools builds `cjson5._core` using the isolated dependencies declared in
pyproject.toml; CMake is optional and builds only the Python-independent core
and its native checks. See [development](docs/development.md) for sanitizer
commands, distribution checks and current limitations.

## Design and development

The first-pass design defines the intended behavior separately from today's code:

- [Requirements](requirements.md): syntax coverage, policies, milestones and open decisions.
- [Architecture](architecture.md): C++ core, Python bindings, ownership and async execution.
- [API](docs/api.md): signatures, defaults, hooks, errors and file protocols.
- [Development baseline](docs/development.md): existing defects, verification plan and next steps.
- [Performance measurements](docs/performance.md): M4 workloads, profiling, memory accounting and measured limits.
- [Agent guidance](AGENTS.md): repository instructions for coding agents.

All documented sync and asyncio calls are implemented. Async calls parse/render
in cancellable native workers, and yield during Python conversion/snapshotting.
Hooks run synchronously on the awaiting task's loop thread with its context.
`aload`/`adump` require async-def stream methods, buffer complete documents and
preserve stream ownership. Ordinary blocking files can be explicitly offloaded
with `asyncio.to_thread(cjson5.load, fp)`; callbacks then run in that worker.

```python
async def update_config(reader, writer):
    settings = await cjson5.aload(reader, allow_duplicate_keys=False)
    await cjson5.adump(settings, writer, indent=2)
```

Responsiveness is cooperative: callbacks, sorting, large scalar conversions,
allocations and final assembly/cleanup can delay the loop. Cancellation stops
new hooks/I/O and signals owned native workers; it cannot undo an in-flight write.
See [M3 measurements and limitations](docs/development.md#m3-implementation).

The repository includes a CC0 1.0 Universal [license](LICENSE).
