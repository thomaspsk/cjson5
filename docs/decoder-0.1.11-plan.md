# 0.1.11 decoder string scanning

Planned tag **v0.1.11**, unpublished source candidate. Publication is pending.

The hs-utils 0.1.10 review finds decoding about 1.9 times MeteorJSON's time on
large bodies, with an extra cost for escaped strings. Its malformed-body checks
confirm the 0.1.10 correctness fixes. This work targets serialization costs;
local measurements cannot establish HTTP throughput gains.

## Scope and acceptance

- Profile parsing, binary normalization, Python construction/cleanup and fixed
  call costs separately for ASCII, escaped, Unicode and tiny bodies.
- Optimize the largest measured cost: scanning plain runs in wide or escaped
  documents. Keep bounded lookahead, original source coordinates, in-place
  ownership, cancellation checks and C++14 portability.
- Preserve JSON5 grammar, strict scalar validation, binary error classification,
  UTF-8/16/32 detection, numeric precision, duplicate policies, hooks and async
  parity. A UTF-8-only transport policy is a separate compatibility decision.
- Verify block edges, dense escapes, overlapping compaction, width retries,
  warnings, malformed input before hooks and reentrant callback failure.
- Compare the published 0.1.10 source and rebuilt 0.1.11 candidate using identical
  fixtures/harnesses. Retain raw samples and identities. Refresh the complete
  pinned eight-library comparison and generate the current README from it.

Requirements: DEC-01–10, DEC-12, ERR-01/02, SAFE-01–04, ASY-03/07 and QA-01.
There is no public signature or accepted-input change, no encoder work and no
new dependency. The native phase remains Python independent and GIL-free only
where it was before; all Python construction and callbacks retain the GIL.

## Verification

Run focused string/Unicode/correctness tests, root discovery through the shared
verifier, fresh wheel/source semantic installs, seeded before/after differential
observations and native/binding ASan/UBSan. Check an older local CPython too.
Inspect archive README/metadata and runtime-source identity, report/table
freshness, Markdown links and the final diff. Remote platform and release gates
remain pending until separately requested and run.
