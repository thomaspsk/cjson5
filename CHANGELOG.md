# Changelog

## 0.1.0rc1 — unreleased

First release candidate. Published to TestPyPI with all 20 wheels and the sdist;
production PyPI publication is pending. The tagged build, artifact hashes and
five architecture installation checks are recorded in
[release evidence](docs/releasing.md#release-evidence).

- JSON5 1.0 decoding, including Unicode keys, comments, trailing commas, escapes,
  hexadecimal numbers and nonfinite floats; UTF-8/16/32 binary inputs.
- Python values, numeric/object hooks, duplicate-key policies, character-based
  diagnostics and depth/size/integer limits.
- Encoding with JSON-compatible defaults and optional JSON5 keys, quotes and
  trailing commas; cycle detection, callbacks and synchronous file APIs.
- Asyncio decoding, encoding and stream APIs with cooperative conversion,
  cancellable native workers, callback context preservation and backpressure.
- Public type declarations, a Python-independent C++14 core, native sanitizer
  checks, and reproducible performance/memory observations.
- Portable wheel build and staged TestPyPI/PyPI publishing workflows, with
  complete-matrix validation and artifact provenance checks.

Initial wheel targets: GIL-enabled CPython 3.11–3.14; Linux glibc 2.28+ x86-64/arm64,
macOS 11+ Intel/Apple silicon, and Windows x64. Successful release builds and index
installations are required before claiming availability. See
[the rollout](docs/releasing.md) for outstanding release gates.
