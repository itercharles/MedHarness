# Design: interface items 3, 4 and 9, one shape for what a command answers

Items 3, 4 and 9 of [the interface issues](2026-11-19-interface-issues.md). Items 11 and 21 settled the `verify` side: a green check never means nothing was checked, and every error starts with the thing to fix. These three bring `build` and `init` into line with that. Read on 0.92.0.

## Item 3: how a report says whether it worked

Today there are four ways:

| Command | Verdict key | `summary` |
|---|---|---|
| `verify *` | `passed` (bool) | yes |
| `build plan`, `build code` | `outcome` (5 values) | yes |
| `build validation` | `result` (3 values) | no |
| `build soup`, `build release`, `build approvals`, `init` | none: exit code, and whether `errors` is empty | no |

A caller that runs several commands must know, per command, where the verdict lives.

**A. Every report has `passed` and `summary` (recommended).** `passed` always agrees with the exit code, as it does in the envelope. `summary` is the one line already printed on stderr, so it costs nothing to compute. `outcome` and `result` stay, because their extra states mean something to a caller:
- `corrected` is not `ok`: a fix pass rewrote the design.
- `rejected` is not `tool_error`: triage turned the CR down, rather than the run breaking.
- `incomplete` is not `failed`: a point did not run, rather than failing.

**B. The exit code is the verdict, and the docs say so.** No new keys. Each build report's section in `docs/interface.md` names its verdict. This is cheaper, but it leaves the per-command knowledge in place.

No caller reads a `build` report's verdict from JSON today, so A adds a key nothing reads yet. I still recommend it: the envelope rule already promises `passed`, and a CI step or agent that runs `build release` after `verify tests` should not need a second rule. If you prefer the stricter reading of "don't invent what nothing uses", choose B.

## Item 4: what an error is

Today:
- `verify *`, `build soup|release|approvals|validation` answer `errors` and `warnings` as strings.
- `build plan|code` answer objects:
  - `errors: [{field, issue, fix}]`
  - `warnings: [{code, message}]`

Since item 21, `issue` already starts with the subject (`CR-001: …`, `src/dose.py: …`). What `field` and `code` add is an internal check name: `impact_analysis.anchors`, `agent_commits_undone`. That is the leak item 21 removed from `verify`. On stderr it shows twice: `FAIL (impact_analysis.anchors) CR-001: …`.

Readers today:
- `field` and `fix`: the PR comment (`--pr`), and stderr.
- `code`: the PR comment, and about 30 test assertions that filter warnings by code.

The fix pass reads its own findings, not the report, so neither option touches it.

**A. Strings everywhere (recommended).** `errors` and `warnings` are `<subject>: <sentence>` strings in every command, under the item 21 rule. The Fix goes on stderr as `Fix: …`, as `verify` does now. The PR comment is rendered from the findings before they are flattened to strings, so it keeps its Fix lines. `RunError` and `RunWarning` are deleted. Tests that filter by `code` match a phrase instead, as the seeded-omission check did in item 21.

**B. Objects everywhere.** Every command answers `errors: [{message, fix}]`, so the Fix reaches a JSON caller, which today gets it from no command. This is item 21's option B, which you deferred until an agent integration needs the Fix in the JSON. That is still the condition. When it comes, it is one change for all commands, made from A's uniform strings.

I recommend A. It matches what you decided for item 21, and B stays one step away.

## Item 9: one word per SOUP fact

The two SOUP commands describe the same three facts in different words:

| Fact | `verify soup` says | `build soup` answers |
|---|---|---|
| A package ships with no SOUP item | "ships but has no SOUP item" | creates it → `items_created` |
| The item records another version | "records 1.2, manifests resolve 1.3" | sets the version → `to_update` |
| An item no manifest resolves | "is in the register but no manifest resolves it" | `orphans` · stderr "orphan(s)" |

The list in item 9 said `build soup` never updates drifted items. That is no longer true: it has written the new version since SRS-068. So `to_update` is now wrong as well as inconsistent: the items in it have already been updated.

**Proposal.** Use one name per fact in both commands:

| Fact | `build soup` key | `verify soup` wording |
|---|---|---|
| ships with no item | `created` | `<package>: ships but has no SOUP item` (unchanged) |
| version differs | `updated` `[{id, name, old_version, new_version}]` | `SOUP-003: records 1.2, ships 1.3` |
| item not shipped | `not_shipped` `[{id, name}]` | `SOUP-003: not shipped: no manifest resolves it` |

"Orphan" goes from the JSON, stderr, SRS-068 and `docs/soup.md`.

**What `build soup` does not do: remove a not-shipped item.** A SOUP item may be linked from RISK and RCM items and from released documents. Removing one is a design change that belongs in a CR, not in a sync. So it is reported and left for a person. I recommend keeping this.

## What changes, by option chosen (3A, 4A, 9 as proposed)

- **`medharness/results.py`:**
  - `SoupReport`, `ReleaseReport`, `ApprovalSheetReport`, `ValidationReport`, `InitReport`, `StageReport` gain `passed` and `summary`, where missing.
  - `RunError` and `RunWarning` go.
  - `SoupReport` keys become `created`, `updated`, `not_shipped`.
- **Services:**
  - `stage_run.py`, `cr_generation.py`, `design_validation.py`: flatten the findings at the end, after the PR comment.
  - `soup_sync.py` and `verify_soup.py`: the new words.
- **CLI:** `cli/build.py` prints `Fix:` lines for `build plan|code`, and the summary from the report.
- **DHF:**
  - SRS-068 (keys and wording).
  - The SRS for `build plan|code` reports, if any names `field` or `code`. I will find them when implementing.
- **Docs:** `docs/interface.md` (regenerated tables; the envelope rule widened to "every report"), `docs/soup.md`, `docs/ai-workflow.md` if it shows a report.
- **Tests:** the assertions on `w["code"]` and on `orphans` / `to_update` / `items_created`. Each command test also checks that `passed` agrees with the exit code.

Breaking for any caller, which is free while there are none. ContourLab's CI reads exit codes only, so it is not affected; I will check when it next upgrades.

## Open questions for the owner

1. **Item 3:** A (`passed` and `summary` on every report) or B (exit code only, documented)? I recommend A.
2. **Item 4:** A (strings everywhere, Fix on stderr) or B (objects everywhere)? I recommend A.
3. **Item 9:** the three names `created` / `updated` / `not_shipped`, with `build soup` never removing an item. Agreed?

## Decided (owner, 2026-11-30)

1. Item 3: A. Every report has `passed` and `summary`.
2. Item 4: A. Errors and warnings are strings everywhere; the Fix is on stderr.
3. Item 9: `created` / `updated` / `not_shipped`; `build soup` never removes an item.
