# 0.1.9 decoding optimization

Released as tag `v0.1.9`; [publication evidence](releasing.md#published-stable-release--019)
records the completed release gates. Original implementation scope: measure parsing, Python object
construction/cleanup and per-call overhead, then optimize measured costs without
changing public syntax, conversion policies or runtime support.

Baseline source is the published 0.1.8 implementation, with version metadata
advanced to 0.1.9 before building. Retain source, extension, fixture, harness and
build identities. The diagnostic embeds the actual binding and native parser;
API timings separately cover str/bytes, strict JSON/JSON5 and pinned references.
Run builds, tests, timings, memory probes and profiles separately.

Acceptance covers SYN-01–08, DEC-01–12, ERR-01/02, SAFE-01–04, ASY-03–08 and QA-01:

- Preserve complete syntax validation before hooks, duplicate order/policies,
  source positions, numeric spellings, limits, exception identity and cleanup.
- Construct ASCII strings directly only when the complete unescaped source is
  proven ASCII. Escapes, Latin-1 and wider input retain checked constructors.
- Keep parsing Python-independent and GIL-free where currently detached; build
  Python objects with the GIL, owned references and initialized list slots.
- Consume an object's key/colon/value in one parser production while preserving
  trivia, EOF diagnostics, depth accounting and cancellation checks.
- Compare the frozen old and new decoders on valid/invalid/generated inputs;
  run meaningful regressions, full root discovery, native/binding ASan/UBSan,
  fresh installed-package tests and a separate older supported interpreter.
- Retain matched focused measurements and phase/profile evidence, then run the
  full pinned eight-library suite and regenerate the complete README comparison.
  Installation commands identify the candidate, conditioned on the live
  publication evidence.

Encoder policy and type support remain outside this implementation scope.
The subsequent maintainer request authorizes commit/PR, CI fixes, merge and
publication using the release runbook. The completed tagged matrix and both
index installation suites are recorded separately from local benchmark evidence.
