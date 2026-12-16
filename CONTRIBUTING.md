# Contributing

Open a [pull request](https://github.com/thomaspsk/cjson5/pulls) against
`thomaspsk/cjson5`, targeting `main`, or
[create an issue](https://github.com/thomaspsk/cjson5/issues/new/choose) for a bug,
improvement or proposed task that another contributor can pick up. Maintainers
prioritize issues by their value and fit with the library. A separate issue is
optional when submitting a PR.

External contributors work in forks and submit focused PRs to `main`; repository
write access is not needed. Small fixes can go straight to a PR. Discuss major
features or compatibility changes first to avoid spending time on an approach
the maintainer cannot accept. The maintainer decides scope, CI approval, merge
and releases; contributors remain responsible for their submissions.

Fork PR workflows require maintainer approval, including for returning external
contributors. Provide local verification results and keep updates focused so the
maintainer can review the current changes before allocating CI. Approval to run
CI is separate from approval to merge. See the
[CI trust policy](docs/workflow.md#ci-trust-and-resource-policy).

Describe the problem and intended outcome. For bugs, include a minimal input,
expected/actual behavior, cjson5 version, Python version, OS and architecture.
The issue chooser provides bug and feature forms; blank issues remain available.
See [security reporting](SECURITY.md) for vulnerabilities.

Before implementation, read [AGENTS.md](AGENTS.md), [requirements](requirements.md),
[architecture](architecture.md), [API semantics](docs/api.md) and
[development](docs/development.md). Changes should preserve the documented sync
and async policies and avoid new runtime dependencies.

## Build and check

Follow the [contribution workflow](docs/workflow.md) from request to reviewed PR.
The same repository skills apply to humans and agents; start with
[AGENTS.md](AGENTS.md). This personal library has no staging/UAT service or
mandatory external ticket system.

Use GIL-enabled CPython 3.11–3.14, a C++14 compiler and CMake 3.22+:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install --require-hashes -r requirements/dev.txt
.venv/bin/python tools/verify.py
```

Use `.venv\Scripts\python.exe` on Windows. The
[verification guide](docs/verification.md) explains import checks, fresh artifact
installations, additional native/binding sanitizers, dependency updates and
failure diagnosis. Run the relevant checks before pushing and include the
results in your PR. Documentation-only changes need link/consistency checks.
Build tools are development dependencies, not runtime dependencies.

Use the [PR template](.github/pull_request_template.md), including AI assistance
and the human checks performed. Explain resulting behavior and actual validation.
Document material API choices and measured performance tradeoffs. Avoid timing
thresholds in ordinary unit tests. Publishing is described in
[the release runbook](docs/releasing.md).
