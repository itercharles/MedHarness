# Design: audit findings M3 to M6, what the release bundle can prove

The G7 dry run ([audit pack](2026-11-30-g7-audit-pack.md), section 5.3) expected seven MedHarness findings. 0.94.1 fixed the two defects: M1, a refused release now says so, and M2, the bundle names no local path. M7 is ContourLab's pin. This covers the four that need a decision.

The rule from the charter and the scope decision still holds: MedHarness records and checks; it adds no regulation-specific checks. Each proposal below is a record or a check of the project's own state, not a clause check.

## M3: the bundle has no index

**Today.** An auditor opens a folder of about 32 files: specifications, plans, traceability reports, `release-baseline.json`, the SBOM, test results and the manifest. Nothing in the folder says what each file is. The mapping exists, but only outside the bundle, in the table at the top of [for-quality.md](../for-quality.md).

**A. A generated `README.md` in the bundle (recommended).** It has a short header and a table:
- the header gives the release, the commit, the verdict (passed, or refused with a pointer to `RELEASE-REFUSED.txt`) and the tool version;
- the table has one row per file or folder: what it is, and the development activity it records.

The activity names come from the same table `for-quality.md` shows. That table moves into code and both are generated from it, so they cannot drift.

**B. Clause numbers in the index.** "IEC 62304 §5.2" beside each row. Auditors think in clauses. But a clause number is a claim that the record satisfies the clause, which is exactly what MedHarness does not claim (for-quality: "what remains yours"). The activities are named the way 62304 names them, so an auditor maps them in seconds.

I recommend A without clause numbers. It is a file listing, not a check, so it stays within scope.

## M4: nothing ties the test results to the released commit

**Today.**
- `build release` records the commit (`commit_sha`) and copies and hashes the JUnit it is given.
- It does not prove the JUnit came from that commit's code. A caller could pass old results.
- It also does not notice uncommitted changes. A bundle built from a dirty tree names a commit whose content is not what was checked.

**What can be proved.** Nothing in a JUnit file names a commit, so the tool cannot prove where it came from. What the tool can prove is the other half: that what it checked *is* the commit it names.

**Proposal (recommended):**
1. **A dirty tree fails with `--write`.** `build release --write` fails when the working tree has uncommitted changes outside `--out-dir`. The error lists them. The Fix says to commit, or to run without `--write` to preview.
2. **A dry run warns instead.** A dry run on a dirty tree passes with a warning, and `release-baseline.json` records `tree_clean: false`.
3. **The test results stay a process fact.** The CI recipe already runs the tests and `build release` in the same job, on the same checkout. `for-quality.md` and the audit pack say so. The CI run record is the evidence, and the bundle's hash of the JUnit links the two.

Pre-1.0, a new error is allowed, so (1) can ship as an error now. Under the stability rule it would otherwise start as a warning.

**A related gap found while checking (3).** The recipe's release job runs on a `v*` tag, but it checks out `ref: main`, so that it can open the REL pull request from there. If `main` has moved past the tag, the tests and the bundle are of `main`'s tip, not of the tagged commit, and `commit_sha` names a commit that is not the release.

The fix is in the recipe:
- check out the tag;
- run the tests and `build release` there;
- open the REL pull request from a branch made at the tag.

`build release` can also check this itself. When it runs on a tag event, it warns if `HEAD` is not the commit the tag points at. I propose the recipe fix plus that warning.

**Not proposed:**
- **Rerunning the tests inside `build release`.** The tool does not know how to run a project's tests, and should not.
- **Checking JUnit timestamps against the commit time.** It is easy to fool and fails honest reruns.

## M5: a dry run has no REL record

**Today.** Without `--write`, `build release` records no REL item. So a dry-run bundle (version `0.0.0-audit`) cannot answer "how was this version fixed?". This is deliberate: a dry run must not change the DHF.

**Proposal: no change.** The real audit should look at a real release: `build release --write` on a tagged commit, then a signed `verify approval --release`. That is section 3 of the audit pack. The dry run was for preparing, and its bundle now says what it is. With M4, a dry run on a dirty tree also says that.

ContourLab has never made a real release with `--write` (finding C6, and checklist item (e) of the 1.0 criterion). So the real audit waits on ContourLab's first real release.

## M6: nothing records which content an AI drafted

**Today.**
- `build plan` and `build code` write DHF items and code, and a person reviews them in the pull request.
- Nothing in the DHF or the bundle says which items a model drafted, with which model, or who reviewed them.

An auditor asking "how do you control AI-generated content?" is answered by a document: the AGENTS.md workflow, ai-security.md and the PR review. There is no record behind it.

**A. The run records itself on the CR (recommended).** `build plan` and `build code` add one entry to the CR's `ai_runs` list:
- the stage;
- the date;
- the model;
- the items or files the run changed.

They already write to the CR: `build code` records the design impact in `affected_items`. The CR specification renders the list. The human review is the PR approval during development, and the release signature at release. Both already exist (ADR-004), so the record links the drafting to the review without inventing a new approval.

**B. A commit trailer convention.** Commits carrying model output get a `Generated-by:` trailer, and `build release` lists them per CR. The tool does not commit, so this depends on the agent or person following AGENTS.md. A is written by the tool itself and cannot be forgotten.

**C. No record; document the process only.** This is the cheapest option, and it leaves the auditor's question answered by prose.

I recommend A. It is a record of what the tool itself did, which is squarely within scope. An agent that drafts outside `build plan` and `build code`, working from `--prompt` in its own session, is not recorded. The CR entry says "drafted by MedHarness", not "no AI was involved", and the docs say so.

## Work, if accepted

| Item | Change | Size | DHF |
|---|---|---|---|
| M3 | `README.md` in the bundle, generated with its activity table shared with for-quality.md | small | SRS-048 T7 |
| M4 | `--write` fails on a dirty tree; a dry run warns and records `tree_clean`; the recipe's release job runs on the tag | small | SRS on `build release`, plus a test point (high risk: one validation case, count 196 → 197) |
| M5 | none; audit pack note only | — | — |
| M6 | `ai_runs` on the CR, written by `build plan` and `build code`, rendered in the CR specification | medium | a new SRS; the CR doc type gains the field |

## Open questions for the owner

1. **M3:** an index without clause numbers (A)? I recommend A.
2. **M4:** `--write` refuses a dirty tree, as an error now while pre-1.0, and the recipe's release job checks out the tag instead of `main`? I recommend yes to both.
3. **M5:** no change, and the real audit uses a real ContourLab release. Agreed?
4. **M6:** A (the run records itself on the CR), B (commit trailer) or C (process only)? I recommend A.

## Decided (owner, 2026-11-30)

1. M3: A, an index in the bundle without clause numbers.
2. M4: `--write` refuses a dirty tree, as an error now; the recipe's release job checks out the tag, and `build release` warns when HEAD is not the tag's commit.
3. M5: no change; the real audit uses a real ContourLab release.
4. M6: A, `build plan` and `build code` record `ai_runs` on the CR.
