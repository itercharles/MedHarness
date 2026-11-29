# Design: N1, every pull request that changes the DHF names its CR

## The rule

A pull request that changes the DHF belongs to one change request, and says which. Two reasons:

- **Today a branch can opt out.** The CI recipe's `change-check` finds the CR in the branch name (`develop/CR-012`). A branch that does not end in a CR ID "is not a change request and is not checked", so a PR from `fix-typo` can rewrite SRS-001 with no impact record at all.
- **R2b needs it.** Tracing a file back to the items it changed with means reading `main`'s history. That only works if each merged change carries its CR ID.

## What "changes the DHF" means

The rule reuses what `verify impact` already reads. A branch changes the DHF when it does either of these:

- **Changes a DHF item**, except CR and REL items.
  - Opening a CR is not itself a change that needs a CR.
  - The release job's pull request (`chore/release-X`) writes only the REL item.

  The rule matches items by the type's `role` (`change_request`, `release`), so a project's own types follow it.
- **Changes a file that a MODULE's `paths` owns.**
  - A project whose modules declare no `paths` has no code check, so code alone does not need a CR.
  - Files under `unowned_paths` (docs, CI, Markdown, lockfiles) never need one.

Everything else passes without a CR: docs, CI changes, dependency bumps that only touch a lockfile.

A `build soup` change rewrites SOUP items, so it needs a CR. Under IEC 62304, a change of third-party software is a change.

## The interface: `verify impact` without `--cr`

`--cr` becomes optional, and no new command is added.

| Run | Answer |
|---|---|
| `verify impact --cr CR-012` | As today |
| `verify impact`, branch changes nothing above | Passes: `No change on this branch needs a CR.` |
| `verify impact`, branch changes SRS-001 or an owned file | Fails, naming what changed, with Fix: `Name the CR this belongs to: run on a branch ending in its ID (develop/CR-NNN) and pass --cr CR-NNN, or open one with item create --type CR.` |

It still reads only the machine: the DHF and the working tree, never GitHub (the CLI boundary).

## The CI recipe

`change-check` stops skipping. It runs `verify impact`, with `--cr "$CR"` when the branch names one, and without it otherwise. `verify tests --cr` still runs only when there is a CR.

One recipe step, in shell, also checks that the PR title contains the branch's CR ID. GitHub's squash merge uses the title as the commit message on `main`, so the CR ID lands in history, which is what R2b reads. This is a GitHub check, so it stays in the recipe, not in a `medharness` command. A merge commit carries the branch name as well, so either way works. A rebase merge drops both, and the recipe cannot fix that; `docs/ci.md` recommends squash.

## The agent guidance

The `AGENTS.md` that `init` writes gains one line: work on `develop/CR-NNN`, and start the PR title with `CR-NNN:`. The AI-stage sketch in `docs/ai-workflow.md` already names branches and titles this way.

## Validation

- **Requirement.** A new SRS, "verify impact without a CR refuses a branch that changes the DHF". Its test points:
  - T1: an item change.
  - T2: an owned file.
  - T3: only a CR or REL item, which passes.
  - T4: only docs or a lockfile, which passes.
  - T5: seeded.
- **Seeded omission.** One row: "the honest change on a branch that names no CR". Stopped, so the table goes to 12 of 15.
- **Recipe guard.** `tests/guards` already checks the recipe's commands. It extends to the unconditional `verify impact` step and the title check.

## Not in this change

- MedHarness's own repository has no CR items: its DHF is SRS only, as `docs/validation.md` says. The rule applies to projects that keep CRs, so this repo does not adopt it.
- The GitLab recipe (T4) and the ContourLab upgrade (T7) come after this, so each takes the rule once.

## Decided (owner, 2026-11-29)

1. A SOUP-only change needs a CR.
2. The recipe enforces the CR ID in the PR title.
3. Code alone needs a CR only once a module declares `paths`.
