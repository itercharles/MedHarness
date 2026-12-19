# CR Implementation Task

You are implementing a Change Request for this product.

CR ID: {{cr_id}}

## Inputs

- The implementation plan: `docs/reviews/{{cr_id}}-Implementation-Plan.md`, reviewed
  and approved with the design
- CR item: `medharness --dhf {{dhf}} item get {{cr_id}}` — `implementation_notes` is the
  CR's summary; `affected_items` lists the DHF items (SRS, SWDD, etc.) produced by
  the design phase
- DHF items linked in `affected_items` — read SWDD items for module-level
  design decisions; read SRS items for requirement detail and verification
  criteria
- Repository context: `AGENTS.md` (or `CLAUDE.md`), `README.md`

## Steps

Do not commit, push or open a pull request, whatever the repository's own
instructions say. Leave your changes in the working tree for whoever started
this run to commit.


1. Read the plan and the CR item. Follow the plan exactly — it was
   reviewed and approved as part of the design PR. Do not re-derive the
   approach or deviate from it unless you discover a concrete blocker, in
   which case note the deviation clearly in a comment.

2. Implement all changes required by the design. Check `AGENTS.md`/`CLAUDE.md` for the
   project's source layout, workspace names, and test file conventions.

3. Follow all coding conventions documented in `AGENTS.md`/`CLAUDE.md`.

4. Run build, tests, then coverage check.

   Check `AGENTS.md`/`CLAUDE.md` for the project's build, typecheck, and test commands,
   and for the JUnit output directory. Run in order — coverage requires the
   JUnit results produced by the test run:

   ```bash
   <typecheck command>
   <test command>                        # produces JUnit XML
   medharness --dhf {{dhf}} verify tests --cr {{cr_id}} --junit <junit-output-dir>
   ```

   `verify tests --cr` checks exactly this CR's items: each requirement it
   touched must be verified by a passing test. If it reports an item without a
   passing test, write that test or put `@links:<ITEM_ID>` in the name of the
   relevant test(s) and re-run tests + coverage until it passes:

   ```ts
   it('@links:SRS-012 @testing:T1 authenticates within 2 s at p95 under nominal load', async () => {
     ...
   });
   ```

   A requirement's `testing` field lists its test points as `T<n>: <what is checked>`.
   Claim each point in the name of the test that checks it, as above
   (`@testing:T2`). In pytest, the `dhf_links` and `dhf_testing` markers write the
   `medharness.links` and `medharness.testing` JUnit properties instead:

   ```python
   @pytest.mark.dhf_links("SRS-012")
   @pytest.mark.dhf_testing("T1")
   def test_authenticates_within_2s_at_p95():
       ...
   ```

   A point with no passing test
   fails `verify tests`. Never renumber a point; a test whose point changed
   follows the new wording.

   Use the `verification_criteria` field on each requirement item as the
   pass/fail condition for the test. If a requirement genuinely cannot be
   automated, set its `verification_method` to Inspection, Analysis or
   Demonstration (`medharness --dhf {{dhf}} item update <ID> --data
   '{"verification_method": ["Inspection"]}'`) and say why in
   `implementation_notes`. A comment in a test file is evidence of nothing:
   only a passing test that claims the ID, or a method that needs no test,
   satisfies `verify tests --cr`.

5. **Reconcile implementation against the plan and DHF items.**

   Run `git diff $(git merge-base {{since_ref}} HEAD)` and `git ls-files --others --exclude-standard`, scoped to
   the source roots listed in `AGENTS.md`/`CLAUDE.md`, to see every file changed: the first does not show a
   new file git does not track yet.
   Then check:

   a. **Code vs implementation plan** — if the implementation deviated from the
      plan (different file, different approach, extra edge case), add a sentence
      saying how to the CR's summary; leave the plan file as it was approved:

          medharness --dhf {{dhf}} item update {{cr_id}} \
            --data '{"implementation_notes": "<summary, with how the build differed>"}'

   b. **Code vs SWDD** — if a module ended up structured differently than its
      SWDD describes (component split, interface changed shape), update the
      SWDD to match:

          medharness --dhf {{dhf}} item update <SWDD-ID> \
            --data '{"content": "<updated description>"}'

   If nothing deviated, no updates are needed — do not make cosmetic edits.

6. Do not modify CR lifecycle or status fields.

7. Keep changes focused on what the CR describes — no unrelated refactoring or
   speculative additions.
