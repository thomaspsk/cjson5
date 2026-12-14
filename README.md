# cjson5

cjson5 is an early C++ extension project for reading and writing
[JSON5](https://spec.json5.org/) from Python. The intended interface follows the
familiar `loads`, `load`, `dumps` and `dump` pattern, with optional explicit
async/await APIs.

The current implementation is a prototype: `loads` returns rewritten text,
`dumps` is a placeholder, and full JSON5 support is not implemented. The version
in setup.py is not a statement of release readiness.

## Design and development

The first-pass design defines the intended behavior separately from today's code:

- [Requirements](requirements.md): syntax coverage, policies, milestones and open decisions.
- [Architecture](architecture.md): C++ core, Python bindings, ownership and async execution.
- [Proposed API](docs/api.md): signatures, defaults, hooks, errors and file protocols.
- [Development baseline](docs/development.md): existing defects, verification plan and next steps.
- [Agent guidance](AGENTS.md): repository instructions for coding agents.

Installation and build workflows are still being established. See the development
baseline for checks performed and current blockers. API examples in the design
documents describe planned behavior and are not supported usage examples yet.

The repository includes a CC0 1.0 Universal [license](LICENSE).
