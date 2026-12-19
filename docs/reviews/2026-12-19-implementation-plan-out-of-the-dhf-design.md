# Design: the build plan leaves the DHF; the CR keeps a summary (#547)

Status: accepted by the owner, 2026-12-19 (all three decisions as recommended); implemented.

## What ContourLab's CRs show

Measured on ContourLab-dev, 2026-12-19, over 58 CRs that have `implementation_notes`:

- **Recent CRs:** the notes are 40–67% of the CR file (CR-064 to CR-072). CR-066 carries 15,058 characters of notes in a 22,430-character file.
- **Over all 58 CRs**, by section:

  | Section | Share of the notes |
  |---|---|
  | Changes Required | 36% |
  | Current State | 15% |
  | Edge Cases & Constraints | 13% |
  | Implementation Steps | 11% |
  | Tests | 9% |
  | Overview | 7% |
  | Implementation record (appended by `build code`) | 3% |

About 85% is working material for `build code`: which files change, how the current
code works, and in what order to build. That detail is reviewed once, then the code and
its PR carry it. Only the Overview and the implementation record say what a design
record keeps: what the CR changed and why, and how the build differed from the plan.

The CR is part of the DHF, so all of this is rendered into the CR specification and
signed at release.

## Proposal

The plan moves to `docs/reviews/<CR>-Implementation-Plan.md`, beside the design review
of the same CR. `implementation_notes` becomes the CR's summary.

**`implementation_notes` is the summary.** Three to eight sentences, saying:
- what the CR changes and why;
- which modules it touches;
- after the build, how the build differed from the plan, if it did.

The `field_written` criteria on the moves to `develop` and `completed` stay as they are,
so a CR still cannot pass either move with no record.

**The plan file** has the sections the plan has today: Current State, Changes
Required, Implementation Steps, Edge Cases & Constraints, Tests. `build plan` writes it in
the design PR, where it is reviewed with the design.

- `docs/reviews/` is already where the AI stages keep their working files.
- The design stage's "this PR changes only the DHF" check already leaves that directory out, so no new path needs exempting.
- The path is relative to the project, which is the DHF's parent, as for the design review.

**Who reads what**

| Stage | Today | Proposed |
|---|---|---|
| `build plan` writes | `implementation_notes` (the plan) | the plan file and the summary |
| design review | judges `implementation_notes` | judges the plan file; checks that the summary says what changes and why |
| `build code` | requires `implementation_notes`, follows it | requires the plan file, follows it; on a deviation, updates the summary (not the plan) |
| code review | compares the code against `implementation_notes` | compares the code against the plan file |
| CR specification | renders the whole plan | renders the summary |
| `verify tests --cr`, `verify dhf` | `implementation_notes` must be written | unchanged |

**`build code` on a CR with no plan file** refuses, as it refuses today a CR with no
`implementation_notes`, and the message says to run `build plan`. It does not fall back
to a long `implementation_notes`. A CR that ContourLab has already designed (in `develop`
with a long note and no plan file) is the only case this affects. It finishes on 0.100.0,
or gets its plan file from `build plan --pr`.

## Alternatives considered

- **Keep the plan in the DHF and cap its length.** A cap that leaves `build code` enough to work from (CR-066's plan is 15k characters) leaves the record as heavy as now. A cap that lightens the record starves `build code`.
- **Remove the field and keep only the plan file.** The completion criteria need a field to check, and the CR specification would then say nothing about what was built.
- **Let `build code` plan for itself, with no file.** The plan is what the design PR approves. Without it, the approval covers the requirements but not how they will be built, and the code review has nothing to compare against.

## Compatibility

- **Existing CRs keep their long notes.** Nothing re-reads them except the CR specification, which renders them as before. There is no migration: rewriting closed CRs is a change to released records for no gain.
- **New CRs** from the release that ships this carry a summary and a plan file.
- **Nothing in the gates changes.** `verify tests --cr` and `verify dhf` still check that the field is written.

## Size of the change

One PR:
- **Prompts:** `cr_generate_dhf.md` (plan file and summary), `cr_review_design.md`, `cr_develop.md`, `cr_review_code.md`.
- **`build code`'s precondition:** the plan file, with a message naming `build plan`.
- **`prompt_assembly`:** hands `build code` the plan file's path.
- **The CR type:** the field's label and description.
- **Docs:** `docs/ai-workflow.md`.

Tests:
- `build code` without a plan file stops before any model runs and names `build plan`.
- `build code` with one passes its path to the model.
- The CR specification renders the summary.

The prompt text itself cannot be tested automatically. The check by hand is ContourLab's
first CR on the release: a summary of a few sentences, and the plan in the file.

## Decisions for the owner

1. **The plan leaves the DHF; `implementation_notes` becomes a summary of three to eight sentences.** Recommended over capping the plan, or removing the field.
2. **The plan file lives at `docs/reviews/<CR>-Implementation-Plan.md`**, beside the design review.
3. **No migration of existing CRs**, and no fallback for a designed CR with no plan file.
