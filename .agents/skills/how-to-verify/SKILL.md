---
name: how-to-verify
description: Build and verify cjson5 locally using the same command as CI, select extra safety checks, and diagnose build, dependency or test failures.
---

# Verify cjson5

[docs/verification.md](../../../docs/verification.md) owns prerequisites, setup,
the dependency lock, commands, troubleshooting and the check matrix. Read it
before running checks; do not replace a failed native build with another import.

After setup, run from the root:

```sh
.venv/bin/python tools/verify.py
```

Use `.venv\Scripts\python.exe` on Windows. Confirm printed imports point to this
checkout's facade and `_core`. The command runs the host's normal CI suite and
returns nonzero on failure. Native changes additionally need the native/binding
sanitizer checks linked in the verification guide; async changes need the
responsiveness/cancellation/thread/context/concurrency cases. Documentation-only
changes need link/consistency checks and `git diff --check`.

Deliver the tested commit/diff, host/Python, commands, observed results and any
blocked or skipped checks. Use actual remote matrix/wheel/sanitizer results for
cross-platform claims. Do not equate a local pass, an awaitable wrapper or merely
configured CI with broader support or responsiveness evidence.
