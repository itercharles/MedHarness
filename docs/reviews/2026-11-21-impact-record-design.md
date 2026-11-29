# Design: `verify impact` judges what the impact record says, not only its shape

## The hole

T2's manual walkthrough found that this record passes `verify impact`, even though SRS-001 changed on the branch:

- all nine dimensions `not_required`, reason `TODO`;
- anchor evidence `TODO`;
- every `unchanged` reason `x`.

Today the gate checks that the record is complete (every key, all nine dimensions, every reviewed item has a reason). It does not check whether the record agrees with the branch, or whether a reason says anything. A reviewer who trusts a green gate is told nothing.

## What changes

Three checks, all in `impact_analysis_closure_errors`. `build plan` and `verify impact` share that function, so both get them.

### 1. A dimension cannot deny what the branch did (error)

Some dimensions have item types. When the branch changes an item of that type, its dimension must be `required` and list the item in `items`.

| Role of the changed item | Dimension |
|---|---|
| `customer_requirement`, `use_case` | product |
| `system_requirement`, `software_requirement` | requirements |
| `architecture` | architecture |
| `risk`, `risk_control` | risk |
| `soup` | soup |

The rule reads the type's `role`, so a project's own types follow it once they declare a role. A type with no role is not checked.

- `design_detail` and `software_module` are left out. A design change inside one module is not an architecture change, and the prompt already says so.
- `test`, `regulatory`, `security` and `usability` have no item type. The rule cannot judge them, and they stay the reviewer's.

Error: `CR-001: SRS-001 changed, but dimension 'requirements' says not_required.` Fix: set it to `required` with SRS-001 in `items`.

### 2. A reason must say something (error)

Every free text in the record is checked: each assumption, each anchor's `evidence`, each `reason` in `unchanged`, `created` and `dimensions`. A text fails when:

- it matches the project's `placeholder_patterns` (the same patterns `verify dhf` uses: `TODO`, `TBD`, `N/A`, `...`), or
- it has fewer than three words.

"x", "ok", "still holds" and "no effect" fail. "No API or data flow changes" passes.

Three words is a floor, not a judgement of quality. It stops the empty reason, and that is all it does.

### 3. The Fix line shows the shape

Today the Fix line ends "(shape in the `build plan` prompt)", and that prompt is 385 lines. The Fix line will carry one complete example:

- one anchor, one unchanged entry, one dimension;
- the nine dimension names and the three verdicts.

The shape also goes into `docs/ai-workflow.md`, so a person writing the record by hand finds it without the prompt.

## What it still cannot do

The gate cannot tell whether a reason is true. "No API or data flow changes" passes even when the API changed. `docs/trust.md` already lists what the checks do not guarantee, and it will say this plainly: the gate makes the record agree with the branch and makes every reason non-empty, but whether a reason is right is the reviewer's call.

## Validation

- **Requirement.** SRS-013 (the record itself) gains T3: a dimension contradicts the branch. It gains T4: a placeholder or a too-short reason. Its text is updated with `item update`.
- **Interface tests.** Both cases go in `medharness/validation/impact.py`, so they run in the tests and in `build validation`.
- **Seeded omissions.** Two rows are added to `seeded.py`: "requirement changed, record says no requirement impact" and "reasons left as TODO". Each is expected to be stopped. `trust.md` regenerates from them, so its count goes from 9/12 to 11/14.
- **Fixtures.** The fixtures that build a passing record (`_analysis` in `validation/impact.py` and `seeded.py`, the unit and integration tests that use "still holds" or "no effect") change to:
  - state the real dimension for each changed type;
  - use reasons of three words or more.

  Expect about 10 test files.

## Not in this change

`verify tests --cr` has the same kind of hole: `implementation_notes: "x"` passes, and it gives no Fix lines. The same reason rule and Fix lines fit there. That is the next change, kept separate so each diff is reviewable.

## Open question for the owner

Three words, and an error rather than a warning. A warning would let "x" pass the gate again; that is the hole. I recommend the error.
