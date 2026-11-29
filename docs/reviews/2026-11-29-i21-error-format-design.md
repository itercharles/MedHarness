# Design: interface item 21, one rule for the start of an error line

## The problem

Every check answers with `errors` and `warnings` as strings, but each check starts them differently:

| Check | What comes before the first colon | Examples |
|---|---|---|
| `verify dhf` | the item ID, or a type pair, or nothing | `SYS-002: SYS satisfies → CRS (count=0, need ≥1)` · `SYS->SRS: 1 uncovered` · `Traceability cycle: …` |
| `verify impact` | an internal check code | `dhf_branch: …` · `impact.SRS-001: …` · `code.src/dose.py: …` · `impact_analysis.anchors: CR-001: …` · `cr: …` |
| `verify tests` | the item ID, a type, or a sentence | `CR-001: \`implementation_notes\` is missing…` · `SRS: 1/2 requirements covered` · `No JUnit XML found under …` |
| `verify soup` | the SOUP ID or the advisory ID | `SOUP-003 …` · `GHSA-…` |
| `verify approval` | a sentence | `The release of 1.0 has no signature…` |

So a reader cannot tell whether the leading token is the thing to fix (`SRS-001`) or a name from inside the code (`dhf_branch`, `impact_analysis.anchors`). Those internal codes also leak into what people read. `verify impact` writes `impact.SRS-001`, where `SRS-001` would do.

## Options

**A. One prefix rule (recommended).** Every line is `<subject>: <sentence>`. The subject is the thing to fix:
- the item ID, when the finding is about one item: `SRS-001`, `CR-001`;
- the file path, when it is about a file: `src/dose.py`, `DHF/config/approvers.yaml`;
- otherwise a plain word for what was checked: `coverage`, `junit`, `diff`, `release 1.0`.

What kind of check found it stays on stderr, where it already is (`FAIL [impact] …`).

**B. Structured findings in the answer.** The envelope gains `findings: [{subject, kind, message, fix}]`, and `errors` and `warnings` are built from it. This gives a caller everything, including the Fix that is printed on stderr today but missing from the JSON. It adds a shape to keep stable, though, and no caller reads it yet. CLAUDE.md says: ship the answer, and extend it when something needs more.

I recommend A. It fixes what a person reads, which is the actual complaint, at the cost of rewording strings. B can follow if an agent integration turns out to need the Fix in the JSON.

## What A changes

| Today | After |
|---|---|
| `dhf_branch: The branch changes SRS-001 … CR-001 does not list them` | `CR-001: the branch changes SRS-001 …, which it does not list in affected_items` |
| `impact.SRS-001: SRS-001 depends on SYS-001 …` | `SRS-001: depends on SYS-001, which this branch changes, …` |
| `code.src/dose.py: src/dose.py changed in MODULE-001 …` | `src/dose.py: changed in MODULE-001, whose design reaches SRS-001, …` |
| `impact_analysis.anchors: CR-001: anchor UC-001 …` | `CR-001: anchor UC-001 is neither changed nor in reviewed_items` |
| `SYS->SRS: 1 uncovered` | `coverage: 1 SYS has no SRS (SYS-003)` |
| `No JUnit XML found under tr.` | `junit: no JUnit XML found under tr` |
| `SRS: 1/2 requirements covered` | `coverage: 1 of 2 SRS covered by a passing test` |

`docs/interface.md` states the rule in two sentences. The subject before the first colon is stable; the sentence after it is prose and may change.

## Validation

- A guard runs every `verify` command on a failing fixture and checks that each error and warning has the form `<subject>: <sentence>`. The subject must be an ID, a path, or one of a short fixed list of words. `tests/unit/test_gate_envelope.py` already runs each gate this way.
- About 30 assertions match today's prefixes (`dhf_branch`, `impact.`, `code.`, `impact_analysis.…`). The seeded-omission check uses them to confirm the right check fired. Those assertions move to the new subjects plus a phrase from the sentence.
- `build plan`'s fix pass reads `field` from the findings, not the strings, so it is not affected.

## Decided (owner, 2026-11-29)

1. Option A: one prefix rule.
2. The seeded-omission check matches a phrase of the sentence, not an internal code.
