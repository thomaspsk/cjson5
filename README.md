# cjson5

cjson5 is an early C++ extension project for reading and writing
[JSON5](https://spec.json5.org/) from Python. The intended interface follows the
familiar `loads`, `load`, `dumps` and `dump` pattern, with optional explicit
async/await APIs.

M0 now provides a buildable native core and Python package. `loads` returns actual
Python dict/list values for a small container-only subset, with quoted unescaped
keys, comments and trailing commas. Scalar values, full Unicode grammar, hooks,
options and binary input are M1 work. `dumps` raises `NotImplementedError` until
M2. This is not a complete JSON5 implementation or a release candidate; the
version in setup.py is not a statement of release readiness.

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

API examples in the design documents describe planned behavior and are not
supported usage examples yet.

The repository includes a CC0 1.0 Universal [license](LICENSE).
