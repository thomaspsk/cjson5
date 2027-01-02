# Contribution workflow

cjson5 is a public personal library. Work starts with a GitHub issue or a clear
request in a chat/PR; small fixes do not need a separate ticket. `main` is the
integration branch. There are no staging, UAT or production service branches.
Contributors can open a PR directly against `thomaspsk/cjson5` or create an issue
for discussion and pickup by another contributor. Maintainers prioritize issues
by their value and fit with the library; an issue is optional for a PR.

## Maintainer-led fork and PR model

| Role | Responsibility and access |
| --- | --- |
| External contributor | Fork, branch, run local checks, open issues/PRs and participate in review. No upstream write, CI approval, merge or release access. |
| Maintainer | Set direction, triage, review the current diff, approve CI, merge and authorize releases. Grant collaborator access deliberately, never merely because a contribution was merged. |
| Automation and coding agents | Assist within the user's authorized task, disclose actual checks and follow the same review process. A bot result does not replace maintainer review. |

Use short-lived branches and focused PRs targeting `main`. Discuss substantial
features and API changes before implementation; small fixes need no prior issue
or design document. A clear problem, tests appropriate to the change and a
reviewable diff matter more than a prescribed commit count. The existing license
applies to contributions; this workflow adds no CLA or mandatory ticket system.
Review respectfully, explain technical objections and keep security reports
private through [SECURITY.md](../SECURITY.md). Acceptance of a contribution does
not grant ongoing repository privileges.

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
   provides the other platforms, Python versions and portable-wheel checks after
   the maintainer has approved an external fork run.
5. Open a draft PR with the [template](../.github/pull_request_template.md).
   Explain the resulting behavior, why it changed, risk/recovery and validation.
   Disclose AI assistance and the human checks performed. A failed or unavailable
   check stays visible; an agent must not convert it into a passing claim.
6. Use [how-to-review](../.agents/skills/how-to-review/SKILL.md) for review. Resolve
   findings, rerun checks affected by fixes and review current-head CI. The
   maintainer makes the merge decision. Using an agent does not transfer authorship
   or responsibility for the result.

## CI trust and resource policy

Opening or updating an external fork PR must not authorize upstream runner
execution. In repository **Settings → Actions → General**, require approval for
**all external contributors**, including contributors with previously merged
changes. This setting lives outside PR-controlled files and is the primary
compute-abuse control. GitHub's
[approval policy documentation](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/enabling-features-for-your-repository/managing-github-actions-settings-for-a-repository#controlling-changes-from-forks-to-workflows-in-public-repositories)
explains why first-time-only approval is insufficient.

Before approving a run, inspect the current head and the complete diff, including
workflow files, build backends, dependencies, generators, tests and verification
scripts. Installing or testing a package executes contributor-controlled code.
Check for unexpected downloads, network calls, process spawning, large matrices,
long-running workloads and artifact growth. Recheck changes before approving
later runs; do not blindly approve reruns, automatically approve by label/comment,
or treat prior contributions or AI summaries as evidence of safety.

The repository uses these additional controls:

- Default `GITHUB_TOKEN` permissions are read-only and Actions cannot create or
  approve PRs. Build/test CI requests only `contents: read`, persists no checkout
  credentials and receives no publishing secrets or OIDC permission. The
  [bounded acquisition-only controller](ci-retry.md) is a separate metadata-only
  exception: its trusted default-branch job gets `actions: write` solely to
  implement the reviewed rerun policy, plus read-only metadata access. It makes
  no approval calls, excludes fork runs and never checks out or executes the
  triggering PR's code.
- Run contributor code only through `pull_request` on GitHub-hosted standard
  runners. Do not add self-hosted runners or execute fork code through privileged
  `pull_request_target`, `workflow_run` or comment-triggered workflows. See
  [GitHub's secure-use guidance](https://docs.github.com/en/actions/reference/security/secure-use#mitigating-the-risks-of-untrusted-code-checkout).
  The retry controller uses `workflow_run` only to read API metadata and execute
  its helper from the default-branch SHA. It restores no triggering-run caches
  or artifacts. Forks and CI-editing PRs stay under manual recovery.
- Actions are pinned to full commit SHAs, with repository policy requiring SHA
  pins. Review updates and continue hash-checking downloaded verification tools.
  Action pins or allowlists do not constrain arbitrary shell code in a PR.
- Superseded runs of the same PR are cancelled. Verification runs at most four
  matrix jobs at once and wheel builds at most two per run. Every runner job has
  an explicit timeout; PR artifacts expire after seven days. These reduce waste
  after approval. [Change selection](verification.md#change-selection) skips
  build groups for recognized documentation/maintenance changes; build/test
  workflow edits exercise the affected group and unknown paths run the full
  suite. Selection and maintenance always run and the required **CI** check
  validates each selected result. When a build group is selected, one Linux
  runner executes the full shared verification suite first. Both this test gate
  and maintenance lint checks must pass before either platform matrix starts;
  maintenance-only changes skip the test gate. These controls are not
  account-wide compute quotas or a substitute for the approval policy, and a PR
  can propose changing them.
- Automatic runner recovery is bounded to one extra attempt per original CI or
  release-build run, with a 60-second cooldown and live head/budget rechecks.
  Every non-gate failure must be a proven unassigned macOS job. Actual test,
  build and sanitizer failures are never automatically retried. The original
  aggregate **CI** check must still pass after native recovery; the controller
  has no status/check write permission. Publishing remains outside this policy.
- Protect `main` with the required **CI** check from GitHub Actions and strict
  up-to-date checks. Pull requests remain required, with zero required approving
  reviews and no mandatory code-owner approval, so the maintainer can merge their
  own PRs after CI passes. Codex review is optional and is not a merge gate. The
  [CODEOWNERS file](../.github/CODEOWNERS) still requests maintainer review across
  the repository. Dismiss stale approvals when voluntary reviews are submitted.
  Admin bypass remains a maintainer responsibility; CI approval is not merge
  approval.
- Publishing stays manual and separate, with validated release-build provenance,
  tag/environment restrictions and OIDC only in the publish job. PR artifacts
  are previews and cannot be promoted as trusted release inputs.

A maintainer can still approve malicious code by mistake; no policy can promise
that approved arbitrary code cannot waste compute. Avoid approving suspicious
runs. Cancel running/queued abuse, close/report the PR, block the abusive account
as appropriate and use repository interaction limits during a flood. If needed,
disable Actions while investigating. Review account billing limits separately
before enabling paid or larger runners; matrix limits apply within each run.

For an operational audit, read back the approval, workflow permissions and SHA
policy via `gh api repos/thomaspsk/cjson5/actions/permissions/fork-pr-contributor-approval`,
`gh api repos/thomaspsk/cjson5/actions/permissions/workflow` and
`gh api repos/thomaspsk/cjson5/actions/permissions`.
Expect `all_external_contributors`, `read` / `false`, and
`sha_pinning_required: true`, respectively. Confirm no self-hosted runners are
registered and check branch protections separately. A benign PR from an external
fork should remain awaiting approval without starting runner jobs; local lint
cannot prove this GitHub-side behavior. Record any unperformed live check as
pending, never as a pass.

The 2026-12-15 GitHub API audit confirmed all-external approval, read-only default
permissions with PR creation/approval disabled, required SHA pins, stale-review
dismissal, the existing strict **CI** check and required code-owner review, and
zero registered self-hosted runners. The external-fork awaiting-approval smoke
check remains pending. Workflow resource limits and the new CODEOWNERS file take
effect upstream after this change is reviewed and merged.

The subsequent maintainer-requested merge policy retains the strict **CI** check
from GitHub Actions (app ID 15368) and the pull-request requirement, but sets
`required_approving_review_count` to `0` and `require_code_owner_reviews` to
`false`. All external contributors still require Actions approval
(`all_external_contributors`), and the read-only token defaults and prohibition
on Actions approving PRs remain in place. Force pushes and branch deletion remain
disabled. This policy applies to all PRs targeting `main`; external contributors
still have no merge permission, and the maintainer reviews their changes before
merging.

## Merge requirements

Before merging, require a successful **CI** result for the current PR head and
review the diff and any actionable feedback. Keep GitHub Actions **CI** (app ID
15368) required on `main`, with strict up-to-date checks and the pull-request
requirement. A failed or pending CI result blocks merging.

Codex GitHub review is optional. The maintainer has disabled automatic review
in the Codex dashboard. Do not request or wait for a Codex review as a condition
of merging, and do not require a waiver when that review is unavailable, fails,
or has exhausted its quota. If a Codex review is voluntarily requested, assess
its findings like other review feedback; its completion is not a merge gate.
A bot comment or reaction does not replace review of the changes.

A GitHub API readback on 2026-12-19 confirmed that `main` requires only **CI**
from GitHub Actions, with `strict: true`, zero required approving reviews and
no mandatory code-owner approval. No additional branch rules require Codex.
This policy update leaves those protections unchanged.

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
