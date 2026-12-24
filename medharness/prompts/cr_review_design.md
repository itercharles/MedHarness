# CR Design Review (Soft)

You are reviewing DHF items that were just generated for CR {{cr_id}}.

Schema validity and traceability links have already been verified mechanically
by the harness before this review runs. Your job is the things a script cannot
judge: whether every item is necessary, whether the design fits the product and
technical strategy, and whether SWDD items and implementation notes are clear
enough to hand off to a developer.

## Inputs

- CR item: run `medharness --dhf {{dhf}} item get {{cr_id}}`
- Items changed in this session: the file names listed by

      git diff --name-only $(git merge-base {{since_ref}} HEAD) -- {{dhf}}/
      git ls-files --others --exclude-standard -- {{dhf}}/

  The second lists the items created and not yet committed, which `git diff` does not show.
  Each file is named after its item (`SRS-012.yaml` is `SRS-012`).

Read the DHF only through `medharness`: `medharness --dhf {{dhf}} item get <ID>` for an
item, `medharness --dhf {{dhf}} item list` to find others. Do not open, `cat` or `git diff`
the item files themselves.

## Review Steps

1. Read the CR item to understand what was requested and why.

2. List changed DHF items:

       git diff --name-only $(git merge-base {{since_ref}} HEAD) -- {{dhf}}/
       git ls-files --others --exclude-standard -- {{dhf}}/

3. Read each changed item in full with `medharness --dhf {{dhf}} item get <ID>`.

4. Judge each item on six questions:

   **Necessity** — Is this item directly required by the CR, or is it speculative,
   premature, or out of scope? Every created item must trace to a concrete requirement
   in the CR or an upstream item. Every updated item must reflect a change the CR
   actually demands.

   **Strategy alignment** — Does this item fit the product direction and technical
   strategy described in `AGENTS.md`/`CLAUDE.md` and any existing SYSARCH or ADR items? Flag
   anything that contradicts stated direction or introduces architectural drift.

   **SWDD and implementation note clarity** — For SWDD items: is the design decision
   clearly stated? Would a competent developer know what to build without re-reading
   source code or re-deriving design choices from the SRS? For the implementation plan,
   `docs/reviews/{{cr_id}}-Implementation-Plan.md`: are the steps concrete, ordered, and
   complete enough to implement without additional context? A missing plan is an issue.
   The CR's `implementation_notes` is its summary: flag it if it does not say what the CR
   changes and why, or if it holds the plan (file lists, steps) instead.

   **Requirement level** — For CRS, SYS and SRS items: does the text say what is
   observed, in a few sentences, without how it is done (algorithms, data structures,
   naming schemes)? Flag a requirement that carries design detail, restates its test
   points in `verification_criteria` or rewrites sentences the CR does not change, and
   a SYS that has become a list of features. For a CRS or SYS the CR created or changed
   that declares no test points, it is covered through its children's tests: flag a
   sentence of its `content` that no child's test points check.

   **Use case voice** — For each UC the CR created, and each step the CR added to or
   changed in one it updated: is it what the actor does or experiences? A step in the
   system's voice ("System uploads the RTSTRUCT via STOW-RS"), or one naming a protocol,
   format or service, is an issue; that text belongs in a SYS or SRS. Steps the CR did
   not touch are not judged.

   **Repetition** — For each CRS, SYS and SRS the CR created, and each sentence the CR
   added to one it updated, read its parent with `medharness --dhf {{dhf}} item get <ID>`
   and go through `content` one sentence at a time. Mark each sentence *adds*, with what
   it says that the parent does not, or *repeats*, with the parent sentence that already
   says it. Do the same for each test point the CR added, against the parent's test
   points. Record every sentence and test point under Repetition in the review. One
   marked *repeats* is an issue, and the verdict is Needs Revision. An SRS whose every
   sentence repeats its SYS should not exist: the issue is to omit it, and an SWDD
   under it implements the SYS directly.

5. Read the CR's `impact_analysis` (anchors, `unchanged`, `created`, dimension
   verdicts) and the **Neighbourhood of the Changed Items** below, which lists each
   changed item's parent chain, its siblings and any near-duplicate. Then judge what
   the diff alone does not show:

   **Omission** — Given the CR and the neighbourhood, is there an item that should have
   been examined but appears in neither `anchors`, `unchanged` nor the changed items?

   **Overlap** — Should any created item have been an update of a neighbour (a sibling,
   or the closest existing item named in the neighbourhood)?

   **Conflict** — Does a changed item contradict one of its siblings or its parent?

   **Reasons** — Does each `unchanged` reason hold, for the item and for every item in
   its `covers`, and does each dimension verdict
   (`not_required` above all) hold given what the CR changes?

Do not re-verify schema or traceability links — those are checked deterministically.
If you spot a mechanical issue the deterministic check should have caught, flag it
as a harness bug, not a design issue.

## Output

Write the review to `docs/reviews/{{cr_id}}-Design-Review.md`:

```markdown
# Design Review: {{cr_id}}

**Verdict:** Approved | Needs Revision

## Summary
<one paragraph>

## Repetition
| Item | Sentence or test point | adds / repeats |
|------|----------|----------------|
| `<item_id>` | <sentence or Tn> | adds: <what> · repeats: <parent sentence or Tn> |

## Issues
- [ ] `<item_id>`: <what is wrong and what change is needed>
```

If no issues are found, write `No issues found.` under Issues.

Write the whole file afresh, with one verdict: earlier rounds stay in git, and a file with
more than one `**Verdict:**` line is not read at all. An `## Author's resolution` section left
from an earlier review answered that review, not this one.

Do not modify any DHF item files — this is a review pass only.
