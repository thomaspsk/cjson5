# Contribution workflow

cjson5 is a public personal library. Work starts with a GitHub issue or a clear
request in a chat/PR; small fixes do not need a separate ticket. `main` is the
integration branch. There are no staging, UAT or production service branches.
Contributors can open a PR directly against `thomaspsk/cjson5` or create an issue
for discussion and pickup by another contributor. Maintainers prioritize issues
by their value and fit with the library; an issue is optional for a PR.

## From request to PR

1. Record the problem, intended behavior, acceptance cases and scope. Reference
   existing requirement IDs when applicable; describe new API decisions in
   [requirements](../requirements.md) and [API semantics](api.md) as needed.
   Ask the maintainer about material scope, compatibility or release decisions.
2. Inspect `git status`, read [AGENTS.md](../AGENTS.md) and the relevant repository
   skill. Preserve unrelated work. Use a focused branch (`codex/` for agent-created
   branches) and keep the diff reviewable.
3. Implement and update relevant docs. For a behavior change, reproduce the issue
   and add meaningful accepted/rejected cases. Use existing characterization
   coverage before changing unfamiliar behavior. Keep generated Unicode tables
   tied to their documented generator/version.
4. Before pushing, follow [verification](verification.md), recording the commit,
   platform, commands, results and limitations. A documentation-only change needs
   link and consistency checks; native changes also need sanitizer evidence. Remote CI
   provides the other platforms, Python versions and portable-wheel checks.
5. Open a draft PR with the [template](../.github/pull_request_template.md).
   Explain the resulting behavior, why it changed, risk/recovery and validation.
   Disclose AI assistance and the human checks performed. A failed or unavailable
   check stays visible; an agent must not convert it into a passing claim.
6. Use [how-to-review](../.agents/skills/how-to-review/SKILL.md) for review. Resolve
   findings, rerun checks affected by fixes and review current-head CI. The
   maintainer makes the merge decision. Using an agent does not transfer authorship
   or responsibility for the result.

## Package acceptance

Ordinary PRs validate the library through editable imports, semantic/async tests,
independent native checks, and fresh wheel/source installations. These are the
library's validation steps; a service deployment or TestPyPI upload is not needed
for every PR. No runtime credentials, database, hosted service or test data from
a private account is needed to run the semantic suite.

For a release, follow [how-to-release](../.agents/skills/how-to-release/SKILL.md)
and the existing [release runbook](releasing.md). Portable-wheel CI validates the
runtime/architecture matrix; TestPyPI rehearses package publication, then exact
artifact hashes are checked before PyPI promotion. Publication is a separate
task. Record the tested version, commit, artifact manifest/run, index-install
results and maintainer acceptance in the release issue/PR. A published broken
version uses the recovery procedure in the runbook; never replace its tag/files.

## Completion evidence

A completed change has acceptance cases accounted for, relevant docs updated,
checks reported accurately, and unresolved risks explicitly recorded. For a PR,
include the issue/request, meaningful review findings and their resolution. For a
release, add actual package-install results. Do not add fictional environment
sign-offs to satisfy a service-oriented checklist.
