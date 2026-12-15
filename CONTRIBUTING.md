# Contributing

Report bugs and propose changes through
[GitHub issues](https://github.com/thomaspsk/cjson5/issues) and pull requests.
Include a minimal input, expected/actual behavior, cjson5 version, Python version,
OS and architecture. See [security reporting](SECURITY.md) for vulnerabilities.

Before implementation, read [AGENTS.md](AGENTS.md), [requirements](requirements.md),
[architecture](architecture.md), [API semantics](docs/api.md) and
[development](docs/development.md). Changes should preserve the documented sync
and async policies and avoid new runtime dependencies.

## Build and check

Use GIL-enabled CPython 3.11–3.14 and a C++14 compiler:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -e .
.venv/bin/python -c 'import cjson5; from cjson5 import _core; print(cjson5.__file__); print(_core.__file__)'
.venv/bin/python -m unittest discover -s tests -v
```

Use `.venv\Scripts\python.exe` on Windows. The import check must point to this
checkout's facade and extension. Add meaningful accepted/rejected cases for
behavioral changes. Native bounds, lifetime and exception changes also need
the [sanitizer checks](docs/development.md#build-and-verification-workflow).

Build and inspect distributions before proposing packaging changes:

```sh
.venv/bin/python -m pip install build twine
.venv/bin/python -m build --outdir /tmp/cjson5-dist
.venv/bin/python -m twine check --strict /tmp/cjson5-dist/*
.venv/bin/python tools/check_archives.py /tmp/cjson5-dist
.venv/bin/python tools/test_distributions.py /tmp/cjson5-dist
```

Use an empty output directory for each build. A fresh source installation may
fetch isolated build dependencies. Build, Twine and cibuildwheel are development
tools, not runtime dependencies; their optional dependency group is `release`
in [pyproject.toml](pyproject.toml). With uv, `uv sync --group release` installs it.

Explain the resulting behavior and relevant validation in a pull request.
Document material API choices and measured performance tradeoffs. Avoid timing
thresholds in ordinary unit tests. Publishing is described in
[the release runbook](docs/releasing.md).
