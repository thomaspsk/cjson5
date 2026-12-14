# cjson5

cjson5 is an early C++ extension project for reading and writing
[JSON5](https://spec.json5.org/) from Python. The intended interface follows the
familiar `loads`, `load`, `dumps` and `dump` pattern, with optional explicit
async/await APIs.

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
```

`dumps` raises `NotImplementedError` until M2; file APIs also belong to M2 and
async APIs to M3. This is a development implementation, not a synchronous release
candidate; the version in setup.py is not a statement of release readiness.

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
commands, expected failures and current limitations.

## Design and development

The first-pass design defines the intended behavior separately from today's code:

- [Requirements](requirements.md): syntax coverage, policies, milestones and open decisions.
- [Architecture](architecture.md): C++ core, Python bindings, ownership and async execution.
- [Proposed API](docs/api.md): signatures, defaults, hooks, errors and file protocols.
- [Development baseline](docs/development.md): existing defects, verification plan and next steps.
- [Agent guidance](AGENTS.md): repository instructions for coding agents.

`loads` and decoder errors/options in the API document are implemented.
Encoder, file and async examples describe later milestones.

The repository includes a CC0 1.0 Universal [license](LICENSE).
