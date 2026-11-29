# Design: R2, `verify dhf` names what the checks cannot see in this project

## The problem

The seeded-omission set stops 12 of 15 omissions in MedHarness's own sample project. A user's project is not that project. `verify impact` follows the project's own links and its MODULEs' `paths`. Where those are missing, a check is not failing; it simply has nothing to follow, and it says nothing.

Two of these are silent today:

- **No MODULE declares `paths`.** Then `verify impact` checks no code at all. Every fresh `init` project is in this state, and nothing tells the user.
- **`impact_depth: 0`.** It turns off both the dependents check and the code check, again without a word.

## What it reports

Each kind is computed from the DHF and its config alone, with no diff and no injection. The checks are deterministic, so whether an omission can be caught follows from the graph. This is the scope decision of 2026-11-14.

| Kind | When | What it means | Fix |
|---|---|---|---|
| **Code is not checked** | No item of the `software_module` type declares `paths` | A change to any source file reaches no requirement; `verify impact` checks DHF items only | Add the files each MODULE owns to its `paths` ([configuration](../configuration.md#what-verify-impact-reads)) |
| **A module reaches nothing** | A MODULE declares `paths`, but no `design_detail` item links to it | A change to the files it owns is checked against no requirement | Link the SWDD items that design it (their `module` field) |
| **An item linked to nothing** | An item of a type in a traceability chain carries no chain link, and no chain link points at it | A change to it reaches no other item, and nothing that changes reaches it | Link it to its parent or children |
| **A type outside every chain** | A type has items and declares link fields, but sits in no `traceability_matrices` path | Its links are not followed by the dependents check | Add the type to a chain in `global.yaml`, or leave it out on purpose |
| **Dependents are not checked** | `impact_depth: 0` | Neither dependents nor code are checked | Set `impact_depth` to 1 or more |

Some types are bookkeeping about a change, not part of the design, and are never reported: CR, DEF and REL (roles `change_request`, `defect`, `release`). The impact graph already leaves them out for the same reason.

An item that `verify dhf` already reports, such as an uncovered requirement or a missing required link, is still listed under "linked to nothing" when it is isolated. The coverage finding says the record is incomplete. The blind-spot finding says what that costs: changes to that item go unchecked.

## Where it appears

In `verify dhf`, as warnings of a new kind: `WARN [blind] …`, each with a `Fix:` line. Every project already runs `verify dhf`, locally and in CI, so no new command is needed.

These warnings never become errors, even under `--strict`. They describe how far the checks reach, not a defect in a record, and a project may leave code unmapped on purpose for a while. `--strict` already blocks on the record defects behind some of them, such as coverage gaps.

## `docs/trust.md`

The page gains a short section, "What the checks cannot see in your project": run `verify dhf` and read its `[blind]` lines. The table of seeded omissions holds for the sample project. In yours, each `[blind]` line names a place where the matching row does not hold. The "missing links" limit stays as it is. Two items that are related but unlinked look exactly like two unrelated items, and no check can tell them apart.

## What it does not do

- **No injection on the user's branches.** The roadmap deferred this: it carries the same information as the static report, at much higher cost.
- **No guessing of missing links**, for example from text similarity. A first version with false positives would teach people to ignore the kind.
- **No suggested `paths` from git history.** That is R2b's third use, built on this.

## Validation

- **A new SRS.** "verify dhf names the parts of the project the checks cannot see", risk high, since `verify dhf` is a high-risk gate. Its test points:
  - T1: no module declares `paths`.
  - T2: a module with `paths` and no design item.
  - T3: an isolated chain item.
  - T4: a type with links that is outside every chain.
  - T5: `impact_depth: 0`.
  - T6: under `--strict` they stay warnings and the exit code is unchanged.
  - T7: a project with all of these mapped prints no `[blind]` line.
- **Interface cases** in `medharness/validation/`, run by the tests and by `build validation`.
- **Expected fallout.** A fresh `init` project now prints one `[blind]` warning, "code is not checked". Tests that assert the starter has no warnings change to expect it. That is the point of the change.

## Decided (owner, 2026-11-29)

1. Warnings only, never errors, even under `--strict`.
2. In `verify dhf`, not a new command.
3. A fresh `init` warns that code is not checked.
