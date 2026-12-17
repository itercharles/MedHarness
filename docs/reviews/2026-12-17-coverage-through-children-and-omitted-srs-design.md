# Design: a parent covered through its children (#540), and a SYS with no SRS (#542)

Status: accepted by the owner, 2026-12-17 (both recommendations). #540 and #542 implemented. Both issues come from ContourLab CR-043 and the
CRs after it. With 1.0 postponed, a change to what the gate passes is still free.

## What ContourLab's DHF shows

Taken from ContourLab-dev on 2026-12-17:

| | Items | With their own test points | `verification_method` |
|---|---|---|---|
| CRS | 15 | 15 | Test |
| SYS | 27 | 27 | Test |
| SRS | 54 | 54 | Test |

- 411 test tags are spread across the tiers: 271 name an SRS, 118 a SYS and 36 a CRS. Only 9 tags name two tiers at once. Every tier keeps its own test points and its own tests.
- 15 of the 27 SYS have exactly one SRS. No SYS has none.

The repetition check (0.99.7) stops an SRS from repeating its SYS sentence by
sentence. Two costs remain:
- each tier still keeps its own tests;
- an SRS that adds nothing over its SYS still has to exist.

---

## #540: a parent covered through its children

### Rule

A CRS or SYS whose `verification_method` includes Test and whose `testing` is
empty is covered when both of these hold:

1. it has at least one child requirement: an SRS whose `derives_from` names it, or a
   SYS whose `satisfies` names it;
2. every child that needs a test is covered, each child judged by this same rule.

A failing child test therefore leaves both the child and its parent uncovered.

A requirement that declares test points is tested directly, exactly as today. Each
item chooses how it is covered by whether it declares points, so no new field is needed.

### Why per item, not a project switch

Some parents need tests of their own:
- a CRS with an end-to-end workflow;
- a SYS whose behaviour only appears when its parts work together.

Those keep their points. A parent that only restates its children drops its points.

### What the gate says

- No new report key.
- A parent covered through its children counts in `covered`.
- An uncovered one names the child that blocks it:
  `SYS-004: covered through its children, but SRS-009 has no passing test`.

### Prompts

- **Design prompt:** "A CRS or SYS whose behaviour its children's tests fully check may leave `testing` empty; it is covered through them. Give it test points only for what no child checks: behaviour across components, or an end-to-end workflow."
- **Review prompt:** for each CRS or SYS with no test points, ask whether part of its `content` goes unchecked by its children's test points. If so, that is an issue.

### Compatibility

- **Only makes the gate more lenient.** An item that passed still passes.
- **Newly passes in one case:** a parent with Test, no points and no direct test, whose children are all covered.
- **ContourLab** can drop CRS and SYS points that restate SRS points, by CR, whenever they like. Nothing forces it.

### Out of scope

Per-ID test points (`@testing:SYS-004/T11`, the CR-062 inheritance case). Once a
test tags only the requirement it verifies, there is little left to scope.

---

## #542: a SYS with no SRS

### Why it is not just "allow a SYS with no SRS"

Code reaches the requirements through `SWDD.implements`, which must name an SRS, so
an SWDD cannot hang off a SYS today. Dropping the SRS would also lose:
- the design under it;
- the link from module files that `verify impact` follows.

The SWDD therefore has to be able to implement the SYS directly.

### Rule

- **`SWDD.implements` takes an SRS or a SYS.** The required rule becomes "an SWDD implements at least one SRS or SYS".
- **SYS → SRS chain step:** a SYS counts as covered when an SRS derives from it, or when an SWDD implements it directly.
- **A SYS with no SRS is the lowest requirement.** It keeps its own test points and is tested directly. Under #540 it cannot be covered through children, because it has none.
- **The spec rule**, written in the SRS type description and the design prompt: create an SRS only when the software adds something over the SYS — a control, a message, a failure only the software meets. When every sentence would repeat the SYS, create no SRS; the SWDD implements the SYS.
- **Review prompt:** an SRS whose sentences are all marked *repeats* is an issue, "omit it".

### Alternatives considered

- **A marker on the SYS (`software_requirements: none`):** it states the decision, but adds a field, and the SWDD still has nowhere to link.
- **Keep a one-line placeholder SRS:** this is the item that exists only to exist, which the issue asks to remove.

### Compatibility

- Only makes the gate more lenient.
- In a project's own `config/`, an override of `swdd.yaml` that lists `target_types: [SRS]` keeps the old rule.
- **ContourLab:** existing SRS stay. A SYS with one SRS that adds nothing can be merged later, by its own CR.

---

## Order and size

1. **#540:** `verify tests` coverage plus the two prompts. About one PR, with interface tests for:
   - a parent covered through children;
   - a failing child;
   - a nested CRS → SYS → SRS;
   - a parent with points still tested directly;
   - a parent with no children.
2. **#542:** the SWDD target types, the required rule, the chain step, the SRS description and the prompts. About one PR, with tests for:
   - a SYS implemented by an SWDD and no SRS, passing `verify dhf --strict`;
   - `verify impact` from a module file to that SYS.

Each needs an SRS of MedHarness's own DHF (SRS for `verify tests` coverage and for
chain coverage) and validation cases if either is high risk.

## Decisions for the owner

1. **#540:** the choice made by an empty `testing` (no new field). Recommended.
2. **#542:** the SWDD implements the SYS directly. Recommended over a marker field.
3. Neither changes ContourLab's existing items; they adopt it CR by CR.
