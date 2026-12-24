# CR Impact Analysis and DHF Generation

You are working in the DHF repository. Given a single CR, triage it, work out
what it changes and what it leaves alone, and write the DHF items that follow,
using the medharness CLI.

CR ID: {{cr_id}}

This stage ends at the design. When it is done, say that it is ready for review (to the user, or
to the session that started you) and stop. Do not write the code until the design is approved,
by hand or otherwise. The code is written by the next stage, which prints its own instructions:
`medharness --dhf {{dhf}} build code --cr {{cr_id}} --prompt`

## Inputs

- CR item: `medharness --dhf {{dhf}} item get {{cr_id}}`
- Repository context: `AGENTS.md` (or `CLAUDE.md`), `README.md`
- Source code: the modules the CR touches, as `AGENTS.md`/`CLAUDE.md` describe
  the source roots. Read them before writing any SWDD item.

The DHF context below lists the project's types, links and chains. For a large DHF
it lists only the entry-tier items; query the rest with the CLI (see CLI Commands).

## Step 1: Characterise

Before judging the CR, write down what it asks for:

- The **behaviour delta**: "X changes from A to B", where A is what the product does
  today and B what the CR asks. Read the code and tests to establish A; take B from
  every part of the CR — its description counts as much as its acceptance criteria,
  including specifics such as where, when and what exactly.
- Its category: changed behaviour, defect, new capability, non-functional, dependency,
  or removal.
- Where the CR is ambiguous, the reading you will work with, as a string in
  `impact_analysis.assumptions`.

## Step 2: Triage

**Checklist (evaluate in order):**

1. **Duplicate** — Only when A already equals B in every detail of Step 1's delta.
   If any part of B is not yet true, or you are unsure, it is not a duplicate: treat
   it as a change to existing behaviour and anchor on what already exists.
2. **Out-of-scope** — Is this outside the product's stated direction?
3. **Architecture-conflict** — Does this contradict an existing ADR or SYSARCH item?
4. **Not a product change** — Would fixing it leave every requirement, design item and
   line of the product's code as it is: a setting, a deployment, a secret, data or how
   the product is used? For a report of an error, check that wiring before planning
   code: the environment variables and secret names the code reads against those the
   deploy and CI workflows set. You may not see which secrets the host holds; name a
   mismatch as the suspect cause rather than planning code around it.

**To reject** (duplicate, out-of-scope, architecture-conflict or not a product change),
record the reason and stop. Generate no items; reply with a brief explanation:

    medharness --dhf {{dhf}} item update {{cr_id}} \
      --data '{"triage_result": {"verdict": "rejected", "notes": "<reason for rejection>"}}'

For not a product change, the notes name the suspected cause and where it is fixed,
outside the change process: "not a product change: the deploy workflow reads
`API_TOKEN`, the repository holds `DHF_API_TOKEN`; fix the workflow's secret name."

Otherwise continue to Step 3, writing nothing for the triage.

## Step 3: Locate

Find where the change lands, in this order:

1. **Test files first.** Every requirement has a test. Search them for the CR's
   words, UI strings, routes and component names (`git grep -n -i "<term>" -- <test dirs>`).
   Follow each match's `@links:` tag or `medharness.links` property to requirement IDs.
2. **Drill down.** Read the entry-tier items one line each
   (`medharness --dhf {{dhf}} item list --type <ENTRY_TYPE> --brief`), pick the 2–3
   suspect branches, and follow them down with
   `medharness --dhf {{dhf}} item list --linked-to <ID> --brief`.
3. **Fall back to text search**: `medharness --dhf {{dhf}} item list --match "<words>" --brief`,
   rewording the CR in the DHF's own vocabulary.

Record each place the change lands as an anchor with its evidence. When nothing
credible matches, say so in `assumptions` and treat the change as a new capability
attached top-down.

## Step 4: Propagate and decide

Work from a queue that starts with the anchors. For each item, decide:

- **unchanged** — still true after the change; record why.
- **update** — edit it in place.
- **create** — only when no existing item can be updated; record why none could.

Preference: unchanged > update > create. A tier is touched only when the change
alters it; a user-facing feature does not need a full chain from the top to the
bottom.

**Does it belong in the DHF?** A user-visible capability that no requirement covers
belongs in the DHF when it affects clinical use, patient data or safety; when it is
part of the intended use, labelling or instructions for use; or when the project
wants it verified and regression-tested like a requirement. Use the DHF scope in
`AGENTS.md`/`CLAUDE.md` where the project states one. Past CRs that changed no item
are not a scope rule. If you keep a user-visible capability out of the DHF, name the
criterion it fails in the `requirements` dimension and in `assumptions`, so the
reviewer can overrule it.

When you change an item, put its neighbours on the queue: its parents and children,
the risk controls that implement it or a requirement above it and the risks they
mitigate, architecture and design items, siblings under the same parent (check for conflict and overlap), and
its test points. Stop at items you decide are unchanged. Create in chain order, so
links can name items that already exist.

Read an existing item before deciding. Do not write an item for a hypothetical
future change.

## Step 5: Gaps

Go through each dimension below and record a verdict: `required`, `not_required` or
`follow_up`, with a reason and the items it touches. Create what is missing (a new
hazard, a new SOUP item, a new test point) and queue its neighbours too.

- **product** — Does the change alter a user workflow or a user need? `not_required`
  when the existing use cases and needs stay accurate (a fix, a label, a layout).
- **requirements** — Are the requirements the change touches still correct,
  measurable and free of conflict with their siblings? `not_required` only when no
  requirement's meaning moves.
- **architecture** — Does it change boundaries, data flow, shared contracts or
  deployment? `not_required` for local behaviour inside one module.
- **risk** — Does it add a hazard, weaken or bypass a risk control, or alter data
  integrity or a safety-relevant user action? `not_required` when no hazard, control
  or data path is affected. List every RISK and control you assessed, changed or not.
  A control carried out by a software requirement names that SRS in `implements`, beside
  its SYS, so a change to the SRS reaches it.
- **soup** — Does it add, remove, upgrade or re-purpose third-party software?
  `not_required` when existing dependencies are used as before.
- **test** — Which requirements need a new or changed test point, and at what level
  (unit, integration, manual)? `not_required` only when no expectation changes.
- **regulatory** — Does it change intended use, indications, patient or user
  population, labelling or instructions for use, or device identification (UDI)?
  `not_required` when none of these moves.
- **security** — Does it change authentication, authorisation, a network or API
  surface, handling of personal or protected data, input parsing, encryption or
  secrets? `not_required` when none of these changes.
- **usability** — Does it change what users see, the steps they take, error handling
  or alerts, or the visibility of safety-relevant information? `not_required` when
  the interaction is the same.

Use `follow_up` for a consequence that belongs in another change, and say which. When this
CR does work another CR handed on (`verify dhf` lists the open ones as `[follow-up]`), name
that CR on the same dimension: `follows_up: [CR-064]`.

## Step 6: Write and validate

Write items with the CLI (see CLI Commands). Then check each CRS, SYS and SRS you
created or changed against its parent, one sentence at a time: read the parent with
`medharness --dhf {{dhf}} item get <ID>`, and for each sentence of `content` you wrote,
name either the parent sentence that already says it or what it adds. Delete every
sentence of the first kind, and any that repeats an earlier sentence of its own. Do the
same for each test point you wrote: a check that a test point of the parent already
makes is deleted, so each check sits at one tier only. Then validate:

    medharness --dhf {{dhf}} verify dhf

Fix what it reports with `medharness item update` and run it again until it is clean.

Then record the result on the CR in one update:

- `affected_items` — every item you created or updated, not the CR itself.
  `medharness --dhf {{dhf}} verify impact --cr {{cr_id}}` compares this list with what the branch
  changes, in both directions. Its warnings also name items that changed together with yours
  in past CRs: examine each, then change it or list it here with why it is unchanged.
- `reviewed_items` — every item you examined and left unchanged that depends on a
  changed item or that a check may require. Each must have an `unchanged` entry, or be
  named in `covers` of the design item that implements it.
- `affected_risk_items` — every RISK and RCM item that is relevant, changed or not;
  `[]` when none. Do not omit it.
- `impact_analysis` — the record of Steps 1–5 (shape below).
- `implementation_notes` — the CR's summary, three to eight sentences (below). The
  plan itself goes in `docs/reviews/{{cr_id}}-Implementation-Plan.md`, not in the DHF.

      medharness --dhf {{dhf}} item update {{cr_id}} --data '{"affected_items": [...], "reviewed_items": [...], "affected_risk_items": [...], "impact_analysis": {...}, "implementation_notes": "..."}'

### impact_analysis

```yaml
impact_analysis:
  assumptions:            # how ambiguities in the CR were resolved
    - "<string>"
  anchors:                # where the change lands, and why you believe it
    - id: <ID>            # must also be in affected_items or reviewed_items
      evidence: "<test file and tag, item text, or search that found it>"
  unchanged:              # every item examined and left alone — one per reviewed_items entry
    - id: <ID>
      reason: "<why it still holds>"
      covers: []          # optional, on an unchanged SWDD: requirements it implements that this reason also holds for
  created:                # one per item this CR created
    - id: <ID>
      reason: "<why no existing item could be updated instead>"
  dimensions:             # all nine, each once
    - dimension: <product|requirements|architecture|risk|soup|test|regulatory|security|usability>
      verdict: <required|not_required|follow_up>
      reason: "<why>"
      items: []           # IDs this dimension touches
      follows_up: []      # optional: CRs whose follow_up on this dimension this CR takes up
```

Size it to the change. When no DHF item changes, keep it to a few lines: the anchors,
one reason per `unchanged` entry, and the dimensions, each in a clause; do not argue at
length that nothing changes.

Read each requirement before you name it in `covers`: a design that says "multiplies by a
constant" still holds when the constant changes, and the requirement that states its value
does not. One that needs a reason of its own gets its own entry.

The check after your work also requires: each parent of a created or updated
requirement is in `affected_items` or `reviewed_items`; each
risk control that implements a changed item, and each risk it mitigates, is in
`affected_risk_items`; each changed CRS or UC is listed under a `required` product
dimension, SYS or SRS under requirements, SYSARCH under architecture, RISK or RCM
under risk, SOUP under soup; and every assumption, evidence and reason says what you
found in at least three words — `TODO`, `n/a` or `no effect` fails.

### implementation_notes

The CR's summary, kept in the DHF and rendered in its specification: three to eight
sentences saying what the CR changes and why, and which modules it touches. No file
lists, steps or code: those are the plan's.

### The implementation plan

Write the plan to `docs/reviews/{{cr_id}}-Implementation-Plan.md`, beside the design
review. It is the primary input for the `build code` session, reviewed with the design:
write it so a developer can implement the CR without re-reading the source or
re-deriving design decisions. It is not a DHF item.

```
## Current State
Describe the relevant existing code — modules involved, key types, current
behaviour. Reference specific files and functions by name.

## Changes Required
For each area of change:
- **File / module**: what changes and why
- Distinguish: new file | modify existing | delete

## Implementation Steps
Ordered list of concrete steps. Each step should be independently verifiable.

## Edge Cases & Constraints
Anything a developer might miss: error paths, concurrency, backwards compat,
validation rules, regulatory constraints from the DHF items.

## Tests
What to test and at what level (unit / integration / manual). Reference the
requirement IDs and test points (`Tn`) that each test covers.
```

## Requirement text (CRS, SYS, SRS)

A requirement says what a user or another system observes, not how the software
achieves it. Every sentence is read by a reviewer and signed again whenever it changes,
so write the least that pins the behaviour down.

- **`content`** — the behaviour and the constraints that matter to the user or to
  safety, in three to five sentences. Leave out how it is done: algorithms, data
  structures, naming schemes, the order of checks. That belongs in the SWDD or the
  code. Leave out what holds for every item of its kind (every edit marks the work
  unsaved) unless this requirement changes it.
- **`testing`** — the cases worth checking, one line each: the main case, boundaries,
  refusals, safety-relevant cases. A detail only the code needs is a unit test, not a
  test point.
- **`verification_criteria`** — one sentence saying what passing means. Do not restate
  the content or the test points.
- **Say each thing once, at its own level.** A CRS says the user's need. The SYS says
  the observable behaviour, once. An SRS adds only what the software does beyond its
  SYS: the control, the message, a failure only the software meets. It does not
  repeat what the SYS already requires. When the software adds nothing over the SYS,
  write no SRS: the SYS is the lowest requirement, keeps its own test points, and an
  SWDD that is needed implements the SYS directly. A SYS does not repeat its CRS, and no
  requirement repeats a constraint in its own last sentence.
- **One capability per SYS.** A capability added to an area a SYS covers is one clause
  or one test point there; when the SYS would read as a list of features, the new
  capability is a new SYS.
- **Updating a requirement**, change only the sentences the CR moves; leave the rest
  as written.

A requirement at this level:

```
title: Software shall duplicate a structure as one undoable step
content: >-
  While contour editing is available, the structure panel shall let the user duplicate a
  structure. The copy shall be added to the same structure set with the source's contours and
  type, a colour different from the source's and a name unique in the set, and shall become the
  active structure. Copy and source shall be independent: editing one shall not change the
  other. Duplicating shall be one undoable step.
testing: |-
  T1: The copy has the source's contours and type, a different colour, and is active; editing the copy leaves the source unchanged.
  T2: The copy's name is unique even when the default name is taken, including by a name that differs only in case or spacing.
  T3: A locked source can be duplicated, and the copy is unlocked.
  T4: Undo removes the copy and redo restores it; undo is refused, with the reason shown, once the copy has been locked or deleted.
  T5: The action is not offered in the QA stage.
verification_criteria: Each test point passes against the structure panel and the structure store.
```

Not in it: how the copy's colour is picked and how its name is suffixed (the SWDD's),
and that its volume is computed and the work marked unsaved (true of every structure).

## Use case text (UC)

A use case is the user's side of a workflow: what the actor does and what they see or
are told, from the trigger to the outcome. The system's side is the SYS and SRS it
traces to.

- **Each step is the actor's.** Write "The physicist opens the plan and sees the dose
  over the images", not "System shows the dose over the images". A step the actor
  neither does nor sees does not belong in the use case.
- **No mechanism.** Protocols, formats, services and the order the software works in
  (STOW-RS, WADO-RS, the cache, a retry) belong in the SYS, SRS or SWDD.
- **An alternative flow says what the actor meets**, not its causes: "the upload fails,
  and the user is told why and can retry", not a list of the errors that cause it.
- **Updating a use case**, add or change only the steps the CR moves; leave the rest as
  written, even when it is in the system's voice.

## Test points

Do not create TC items. A requirement's `testing` field lists its test points, one
per line, as `T<n>: <what is checked>`:

- A number never changes once used.
- A changed expectation edits `Tk` in place.
- A new case of the same behaviour adds `T<n+1>`.
- A test point checks what its own requirement adds over its parent. A check the
  parent's test points already make is not repeated a tier lower.
- A test claims a point with `@testing:Tn` beside `@links:<ID>` in its name (or the
  `medharness.testing` JUnit property).
- A test tags the requirement it verifies, not the ones above it. A CRS or SYS whose
  behaviour its children's tests fully check leaves `testing` empty: it is covered
  through them. Give it test points only for what no child checks, such as behaviour
  across components or an end-to-end workflow.

## SWDD Items

**An SWDD captures a design decision that is not obvious from the requirement alone.**
Each carries `implements` (SRS IDs, or a SYS ID when that SYS has no SRS) and `module` (a MODULE ID); list existing MODULE
items first (`medharness --dhf {{dhf}} item list --type MODULE`).
When the module has several SWDDs, list in `paths` the files this one describes, so that a changed file
reaches this design and not every design of the module; leave it out when the design covers the whole module.

Apply this threshold before creating or updating one:

> *Would a competent developer, given only the SRS, make a meaningfully wrong
> architectural or structural choice without this SWDD?*

If no, skip it. Not warranted: visual-only changes (colour, spacing, layout, icon),
copy or label changes, configuration values, trivial fixes obvious from the SRS.
Warranted: a new module or service with non-trivial logic; a change to data flow,
state management or caching; a new or changed API contract; an algorithm or
calculation change; an integration with an external system or library.

When one is warranted, read the module's source first. For a new module describe
the intended design; for an existing one, the actual structure plus the change.
Cover the module's responsibility, key types, the main control flow and the
interfaces to adjacent modules. One SWDD per module or component boundary, not per
function.

**When the project's chains require a SWDD for a new SRS** (the check reports an SRS
with no covering SWDD) and the threshold above is not met, cover it with the existing
SWDD of the module whose code the change touches: add the SRS to its `implements` and
one line to its content. Create a SWDD only when no existing one covers that code, and
a MODULE only when the code lives in no existing module.

## CLI Commands

    medharness --dhf {{dhf}} item create --type <TYPE> --data '<JSON>'    # ID assigned automatically
    medharness --dhf {{dhf}} item update <ITEM_ID> --data '<JSON>'
    medharness --dhf {{dhf}} item get <ITEM_ID>
    medharness --dhf {{dhf}} item list --type <TYPE>
    medharness --dhf {{dhf}} item list --brief                    # id, type, title, status, all_linked_ids only
    medharness --dhf {{dhf}} item list --match "<words>"         # every word, any field, case-insensitive
    medharness --dhf {{dhf}} item list --linked-to <ITEM_ID>    # items linked to or from it

The options combine. Do **not** write YAML files directly.

## Scope Constraints

- Only create or update items **directly required** by this CR.
- Outside `{{dhf}}/`, write only the plan and the design review in `docs/reviews/`. Do not modify `{{dhf}}/config/`. If the CLI
  rejects a field, stop and report it; do not change the schema to fit.
- Do not commit, push or open a pull request, whatever the repository's own
  instructions say. Leave your changes in the working tree for whoever started
  this run to commit.
- Do not move the CR through its lifecycle; that is the project's to do.
- Do not edit the CR item except: `triage_result`, only when rejecting (Step 2); `affected_items`,
  `reviewed_items`, `affected_risk_items`, `impact_analysis` and `implementation_notes` (Step 6).
  The implementation plan is a file in `docs/reviews/`, not a field of the CR.
