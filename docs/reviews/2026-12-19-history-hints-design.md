# Design: `verify impact` names what changed together in past CRs (#555, R2b)

Status: accepted by the owner, 2026-12-19 (all three decisions as recommended); implemented; removed 2026-12-24 (#706), see the last addendum.

## The problem

`verify impact` follows the links in the DHF and the files each MODULE's `paths` owns.
Two related items with no link between them look the same as two unrelated ones, and no
link-based check can tell them apart (`docs/trust.md`: a link nobody created cannot be seen). Git history can: items and files
that changed together in past CRs are likely to change together again.

The scope decided on 2026-11-14 (`docs/reviews/2026-11-19-positioning-gaps-plan.md`, R2b):
- **Uses, from low risk to high:** context for `build plan`, then a `verify impact` warning, then suggested `paths`. Start with the first.
- **No blocking** until the accuracy is known.
- **Computed from git history** each time, with no index.

## How history is read

**The unit is a CR, not a commit.**
- Walk the first-parent history of the base branch (`since_ref`, `origin/main` by default).
- Group commits by the first `CR-NNN` in each subject. The CI recipe merges with squash, so the subject is the PR title, which names the CR.
- ContourLab merges with merge commits instead. Their subjects carry the branch name, which names the CR, and a merge's diff against its first parent is the whole PR.
- A commit that names no CR is left out.

For each CR this gives:
- the DHF items it changed, leaving out the bookkeeping types CR, DEF and REL, as the impact graph does;
- the code files it changed (outside the DHF and `docs/reviews/`).

A CR that changed more than 60 code files is left out as a sweep (a reformat or a rename), whose pairs are noise. The read covers the last 500 first-parent commits. On ContourLab it takes 0.02 s.

**A hint:**
- An item Y is a hint for X, which is a changed code file or a changed DHF item, when Y changed with X in at least 2 past CRs.
- Those CRs must also be at least half of the past CRs that changed X.
- The hint is reported only when the current CR neither changes Y nor lists it in `reviewed_items`.

## What ContourLab's history shows

ContourLab-dev, 2026-12-19: 269 first-parent commits, 58 CRs, 48 of which changed both code and DHF items.

**Method:** each CR is replayed against only the CRs before it. A hint counts as *right* when the CR changed the item or listed it in `reviewed_items`, so someone judged it relevant.

| Source of the hint | Threshold | Hints per CR | Right |
|---|---|---|---|
| The CR's code files | any co-change | 22.1 | 9% (changed only) |
| The CR's code files | ≥ 2 CRs, ≥ 50% | 2.0 | 69% |
| The CR's changed items (each left out in turn) | ≥ 2 CRs, ≥ 50% | 2.4 | 78% |
| The CR's anchors | ≥ 2 CRs, ≥ 50% | 1.1 | 51% |

**Raw co-change is useless and thresholds fix it.** One shared CR is chance; two, at half or more of the item's history, is a pattern.

**History adds what the links miss.** Of the right hints from code files, about half (0.6 per CR) are items that today's MODULE `paths` → SWDD → SRS links do not reach at all.

**The warnings would be few.** A hint becomes a warning only when the CR neither changed nor reviewed the item: about 0.6 per CR from code and 0.5 from items. These are the cases the replay cannot score: an item the CR missed, or a pairing that no longer holds. The misses that were scored cluster on a few files many CRs touch (CR-064 and CR-067: the main UI views). The 50% rule thins these out but does not remove them.

**Anchors are not the input.** They are known only after the model has written `impact_analysis`, and they score lower than the changed items.

## Proposal

**One check, `check_history`, in `design_validation`, beside `check_near_duplicates`.**

`verify impact --cr` reports it under `warnings`:

    SRS-014: changed with SRS-010 in 3 of 4 past CRs (CR-050, CR-061, CR-067); CR-072 neither changes nor reviews it
    SWDD-021: changed with src/client/views/StructurePanel.tsx in 2 of 3 past CRs (CR-061, CR-067); CR-072 neither changes nor reviews it

- There is one line per hinted item, naming the strongest source.
- It never blocks, even when `verify impact` runs under CI. A co-change is not a dependency.

**Where it shows up**
- **Design stage:** `build plan` adds the same warnings to its report, as it does `check_near_duplicates`. The prompt's step that runs `verify impact` gains one sentence: a history hint is a candidate for review; examine it, then change it or list it under `reviewed_items` with why it is unchanged. That is the "context for `build plan`" use. The hints reach the model while it is designing, from the items it has changed so far, not in the prompt up front, when nothing has changed yet.
- **Code stage and CI:** the same check, with the branch's code files as sources too. That is the "`verify impact` warning" use.

**When it says nothing**
- **No CR-tagged history** (a new project, or a project not following the convention): nothing, since there is nothing to learn from.
- **A shallow clone:** one warning, saying history was not read and that a full clone (`fetch-depth: 0`, as the CI recipe has) enables it. A check that cannot run says so.

**Suggested `paths` (the third use) is not in this change.** It is a separate step on the same history, when R2's `[blind]` "code is not checked" warning has a user who wants it.

## Alternatives considered

- **Per commit, not per CR.** A design PR and its code PR are separate commits, so per-commit grouping never pairs a requirement with its code. That is the pairing that matters.
- **An index of pairs kept in the repository.** Rejected in the 2026-11-14 scope, and not needed: reading history costs 0.02 s.
- **Configurable thresholds.** Nothing asks for them yet. Two measured constants, documented, can become keys when a project shows it needs others.
- **Blocking.** A co-change is evidence, not a dependency, and the replay cannot score the cases the warning would fire on.

## Records

- **A new SRS:** "verify impact names items that changed together in past CRs".
  - Rated medium, as SRS-077 and SRS-089 are: it never blocks.
  - Test points, each in a real git repository with CR-tagged merges:
    - a hint from an item, and one from a code file, are named with the count and the CRs;
    - an item the CR changes or reviews is not hinted;
    - one shared CR, or a share under half, is not a hint;
    - a commit with no CR ID, and a sweep, are ignored;
    - a shallow clone says history was not read;
    - the exit code is unchanged.
- **Docs:** `docs/ai-workflow.md` (what `verify impact` reports) and `docs/trust.md` (the limit on links nobody created now has a partial answer).
- **CHANGELOG** under Added. ContourLab is told when it ships.

## Decisions for the owner

1. **The unit is the CR**, read from the first-parent history by the CR ID in each subject.
2. **A hint needs 2 or more past CRs, at 50% or more of the source's history**; sweeps of more than 60 code files are left out; history goes back 500 commits.
3. **Uses 1 and 2 ship together as one never-blocking `verify impact` warning**, which `build plan` also reports and the prompt asks the model to examine. Suggested `paths` waits.

## Addendum, 2026-12-24: a sweep over items (#696)

ContourLab's CR-113 got 33 warnings, 27 of them resting on the same few wide CRs. The sweep rule counted code files only. CR-090 changed 98 items and one file, so every pair among those items had one shared CR for free, and any second CR made it a hint. The median CR changes 2 items.

Replayed as above over 89 CRs, the last 25 of which came mostly after CR-090. "Neither" is a hint the CR neither changed nor reviewed.

| Rule | Last 25: hints | Changed | Neither | All 89: hints | Changed | Neither |
|---|---|---|---|---|---|---|
| Today | 200 | 37 (18%) | 100 | 322 | 76 (24%) | 149 |
| Leave out CRs of more than 30 items | 132 | 27 (20%) | 61 | 254 | 66 (26%) | 110 |
| More than 20 items | 116 | 21 (18%) | 51 | 235 | 59 (25%) | 100 |
| Three shared CRs | 68 | 10 (15%) | 30 | 123 | 30 (24%) | 55 |

**A CR that changed more than 30 items is left out.** It removes a third of the recent hints at the same accuracy or better. A lower limit, or three shared CRs, also loses hints that were right, in the same proportion. A change to SRS-015 alone goes from 32 hints to 1, SRS-009, which CR-113 found useful.

Limits: only CR-090 is above 30, so the number separates one sweep from ordinary work in one project. "Changed" does not prove that the hint was needed.

## Addendum, 2026-12-24: no hint for what a finding asks (#699)

ContourLab replayed CR-113 and CR-114 on 0.111.0: 6 hints each, of which 8 of the 12 named an item that the same run already failed for.

**An item that a finding asks to change or review is not hinted.** Settling the finding settles the hint too, so the hint says nothing more. What is left names items that no link and no `paths` reach, which is what history was added for.

**A file that many CRs touch keeps its weight.** Replayed over 92 CRs, leaving out files changed in more than 8 past CRs removes 3 of 269 hints. The limit has to go down to 4 past CRs to remove 20, and 6 of those were changed or reviewed by the CR.

Limits: in those two CRs none of the 4 hints that remain was relevant. If the next CRs are no better, the question is whether the check is worth keeping, not which threshold to turn.

## Addendum, 2026-12-24: removed (#706)

ContourLab counted every hint in five CRs (CR-113, CR-114, CR-117, CR-118, CR-119). Leaving out those that repeat an error or name a listed risk, 5 remained: SWDD-004, SYSARCH-001, MODULE-011, UC-007 and RCM-029. None led to a change. The replay above scored a hint as right when the CR changed or reviewed the item, but most of those items were asked for by the links anyway.

**The owner decided to remove the check.** The warning about a design whose text names a changed file stays, and covers part of what no link reaches. A link nobody created is otherwise not seen, as `docs/trust.md` says.

Limit: the count comes from one project, whose links are dense. Bring the check back only with a project where it finds something the links miss.
