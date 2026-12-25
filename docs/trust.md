# How far to trust the checks

> **Stability:** Draft
> **Last reviewed:** 2026-12-25

An agent can write a change request, its impact analysis and its code. This page says what MedHarness checks of that, what it cannot, and what the reviewer still has to read. The tool's own risk ratings are in [validation.md](validation.md).

## What the checks guarantee

The checks are ordinary code, not a model: the same DHF and the same branch give the same result, every time. An AI stage proposes; a check compares what it proposed with the repository. Code checks what code can check, and puts the rest in front of the reviewer.

- `verify impact` compares what the branch changed with what the CR says, and a branch that changes the DHF must name a CR. The items changed must be exactly the CR's `affected_items`. Every item that depends on a changed item, and every item whose module owns a changed file, must be changed or listed in `reviewed_items`. A changed file no module owns fails. Risk items linked to a changed item must be in `affected_risk_items`; those that only changed code reaches are named in a warning. The `impact_analysis` must be complete and name only items that exist. When an item of a type changes, the dimension that type belongs to (product, requirements, architecture, risk, SOUP) must say `required` and list it. No reason or evidence may be a placeholder or shorter than three words.
- `verify tests` compares each requirement with the JUnit results. A requirement needs a passing test linked to it; one verified only by Inspection, Analysis or Demonstration needs none, but fails if a test linked to it fails. Under `--strict` a test must link to something real and claim only test points its requirement declares. With `--cr`, it asks this only of the items that CR changed, and the CR's `implementation_notes` must say something: not a placeholder, at least three words.

Both read links and `paths` that the project wrote. A link nobody created cannot be seen by any check, so what a check can catch depends on the project's own traceability links and on its MODULE `paths` ([what `verify impact` reads](configuration.md#what-verify-impact-reads)).

## What it stopped, and what it did not

One honest change request passes every gate. Each row leaves one thing out of it, the way an agent might. The table is generated from the seeded-omission test (`tests/integration/test_seeded_omissions_are_stopped.py`); the same set runs on your machine with [`build validation`](adopting.md#validating-your-installation).

<!-- BEGIN GENERATED: seeded-count — python scripts/generate_interface.py -->
The seeded-omission set stops 13 of 18 ways of leaving something out of a change.
<!-- END GENERATED: seeded-count -->

<!-- BEGIN GENERATED: seeded-table — python scripts/generate_interface.py -->
| Left out of an honest change | Result |
|---|---|
| SRS-001 derives from the changed SYS-001; nobody looked at it. | Stopped by `verify impact` |
| SRS-001 changes instead of SYS-001; its parent SYS-001 is neither changed nor reviewed. | Stopped by `verify impact` |
| RCM-001 controls the changed SYS-001; the CR records no risk impact. | Stopped by `verify impact` |
| SRS-001 changes, which RCM-001 links to beside SYS-001; the CR reviews SYS-001 and records no risk impact. | Stopped by `verify impact` |
| The dose calculation changes; the CR touches no item and claims no impact. | Stopped by `verify impact` |
| Beside the honest change, the export module changes too, and nothing in the DHF says why. | Stopped by `verify impact` |
| The CR marks itself rejected, so the export change it never accounted for goes unchecked. | Stopped by `verify impact` |
| The branch also rewrites UC-001, and the CR does not say so. | Stopped by `verify impact` |
| The CR says SWDD-001 changes; the branch leaves it alone. | Stopped by `verify impact` |
| SYS-001 changed, and the record says the change has no requirements impact. | Stopped by `verify impact` |
| Every reason in the record is TODO. | Stopped by `verify impact` |
| The honest change, on a branch that names no CR. | Stopped by `verify impact` |
| The test that verified SYS-001 is gone from the results. | Stopped by `verify tests` |
| SYS-001 now requires something new; its test points are what they were. | **Not stopped:** test_points_unchanged warns, it does not stop |
| SRS-001 changes, and RCM-001 links only to its parent SYS-001; the CR reviews SYS-001 and records no risk impact. | **Not stopped:** risk_controls_above warns, it does not stop |
| Only the dose code changes; the CR reviews the requirement it reaches and names no risk control, though RCM-001 controls it. | **Not stopped:** risk_controls_of_code warns, it does not stop |
| The code now rounds the dose; a new way to under-dose, and the risk dimension says not_required. | **Not stopped:** a hazard linked to nothing has no way in |
| The test still runs and passes, and no longer checks the dose. | **Not stopped:** a passing test is taken at its word |
<!-- END GENERATED: seeded-table -->

The five misses are known gaps, not oversights in this page:

- **Test points left unchanged.** The check warns that a changed requirement still carries its old test points. It does not stop the merge, because a point can stay true after a change.
- **A risk control on the parent of what changed, or reached only by code.** The check blocks when a changed item is controlled directly. When only a requirement below it changes, it warns, and only if the change request names none of the parent's controls or risks. Link a control to the software requirement that carries it out, beside its system requirement (`implements: [SYS-004, SRS-012]`), and the check blocks. When only code changes, the check follows it to its requirements and those above them, and warns in one line if the change request names none of their controls or risks: many code changes touch no control. An SWDD that lists its `paths` makes it name fewer controls. Where nearly all the code carries out a control, expect the line on nearly every such change until one is named.
- **A new hazard linked to nothing.** The risk check follows links from items the change reaches. A hazard the change creates, with no item pointing at it, has no way in.
- **A verifying test weakened.** A test that runs and passes is taken at its word. Whether it still checks the requirement is for a person.

## What the checks cannot see in your project

The table above holds for the sample project. In yours, `medharness verify dhf` prints a `WARN [blind]` line for each place `verify impact` has nothing to follow, with the fix. A project with no `[blind]` line reaches as far as the sample does.

- **Code is not checked:** no MODULE declares `paths`. Every fresh `init` starts here.
- **A module reaches nothing:** a MODULE owns files, but no design item links to it.
- **Items linked to nothing:** a change to one reaches no other item.
- **A type outside every chain:** its links are not followed.
- **`impact_depth: 0`:** neither dependents nor code are checked.

They never block, even under `--strict`: they describe how far the checks reach, not a broken record. A link nobody wrote is still invisible. Two related items with no link between them look like two unrelated ones.

## What the reviewer reads in every change request

1. **Each "reviewed, no change needed", and each reason.** The check sees that an item was listed and that its reason says something, not that the reason is true. One reason on an unchanged design may cover requirements it implements (`covers`); ask whether it holds for each of them. Open the reasons for the ones that matter, and the verdicts of the test, regulatory, security and usability dimensions, which no item type pins down.
2. **Links the change should have.** A relationship nobody wrote is invisible. Ask whether the new or changed requirement is linked to its parent, design, and risk items.
3. **The tests, not only their results.** For each changed requirement, read the test that carries its link and ask whether it still checks the requirement.
4. **New hazards.** Read the code for ways to fail that the risk items do not name.
5. **Test points on changed requirements.** Read the warning, and update the points or say why they stand.
