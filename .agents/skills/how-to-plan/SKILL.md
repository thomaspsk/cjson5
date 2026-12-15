---
name: how-to-plan
description: Scope a cjson5 issue or requested change into acceptance cases, affected components and appropriate verification before implementation.
---

# Plan a cjson5 change

Read [AGENTS.md](../../../AGENTS.md) and its context links. An issue or the chat
request is sufficient; no external ticket is required. Inspect the current
implementation and `git status` before proposing work.

Identify the observable problem, expected behavior, accepted/rejected cases,
affected Python/native layers and relevant requirement IDs. Use
[architecture](../../../architecture.md) to trace source ownership, GIL and async
boundaries. Separate current behavior from historical records linked by development.md.

For a small fix, a short explanation is enough. For a material change, record
the plan in the issue/PR: scope, API/compatibility decisions, risks, implementation
steps and checks selected from [verification](../../../docs/verification.md).
Ask the maintainer when a material scope/API/release decision is unresolved;
routine choices use the documented defaults. Do not expand the task to all draft
requirements or add an approval gate to ordinary local work.

Deliver acceptance criteria and a concrete implementation/verification path that
another contributor can follow. Then proceed within the user's authorized scope.
