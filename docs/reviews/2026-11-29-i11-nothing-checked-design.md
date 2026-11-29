# Design: interface item 11, a green check never means "nothing was checked"

## The problem

A passing check can mean two different things today: "checked, and it holds", or "there was nothing to check". The answer looks the same either way. These are the actual answers, from runs on 0.89.0:

| Run | Exit | Says |
|---|---|---|
| `verify approval`, no `approvers.yaml` | 0 | summary: "Approvals are not configured (no approvers.yaml): nothing checked." |
| `verify approval --release 1.0`, no `approvers.yaml` | 1 | "Approvals are not configured … cannot be signed." |
| `verify tests` with no JUnit found | 1 | "No JUnit XML found under …" |
| `verify soup`, no SOUP items | 0 | summary only: "No SOUP items in DHF." |
| `verify soup`, items but none with an `ecosystem` | 0 | one warning per item |
| `verify tests --cr`, the CR changed no requirement needing a test | 0 | summary "0/0" |
| `verify dhf`, a DHF with no items | 0 | summary "0 item(s) checked" |

A reader of a CI log, or a caller reading only `passed`, cannot tell the green ones apart. `verify approval` is the worst case, because its whole purpose is to say a person signed.

## The rule

Two cases, told apart by whether the check had what it needs:

1. **The check cannot do its job, so it fails.** Its input or configuration is missing:
   - no JUnit,
   - no approvers list,
   - an unreadable diff or DHF.

   The Fix names what to add. Running a check means you want its answer. If you do not, do not run it.
2. **The input is there but holds nothing in scope, so it passes, and a warning says nothing was checked.** That warning goes in `warnings`, not only in the summary, so it shows in the CI log as a `WARN` line. Examples:
   - a CR that changed only design items,
   - a register whose packages have no ecosystem,
   - a DHF not yet started.

In both cases, the summary states how many things were checked.

## What changes

| Run | Today | After |
|---|---|---|
| `verify approval`, no `approvers.yaml` | pass, "nothing checked" | **fail**. Fix: add `DHF/config/approvers.yaml` ([signing a release](../ci.md#signing-a-release)). During development, approval is the PR review, so a project that does not sign releases does not run this check. |
| `verify soup`, no SOUP items | pass, summary only | pass, plus `WARN`: "No SOUP items in the DHF: nothing was scanned." |
| `verify soup`, none checkable | pass, per-item warnings | unchanged, plus summary "0 of N SOUP item(s) scanned" |
| `verify tests --cr`, nothing in scope | pass, "0/0" | pass, plus `WARN`: "CR-012 changed no requirement that needs a test: no test result was checked." |
| `verify dhf`, no items | pass, "0 item(s) checked" | pass, plus `WARN`: "The DHF has no items: nothing was checked." |

`verify tests` without JUnit, and `verify approval --release` without approvers, already fail and stay as they are.

## Validation

- **SRS-063** turns around. It says `verify approval` with no approvers list *passes* "so that a project that does not sign releases is not blocked". It will say the check fails, naming the missing list. Its T1 changes with it.
- **SRS-054 T2** (no SOUP items passes, saying so) gains the warning.
- A test point on the SRS for `verify tests --cr` scope, and one on a `verify dhf` SRS, for the two new warnings.
- `docs/interface.md` "result envelope" gains the rule in two sentences.

## Decided (owner, 2026-11-29)

1. `verify approval` with no approvers list fails.
2. An empty DHF or SOUP register passes with a warning.
