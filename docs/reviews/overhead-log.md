# Overhead log

This log measures the charter's [overhead measure](../charter.md#how-we-know-it-works). The owner decided the threshold on 2026-12-02. One row is one ContourLab change request, counted from MedHarness 0.99.3. The owner restarted the 1.0 count twice on 2026-12-03: at 0.99.2, after the review of CR-037 found item update re-quoting and folding DHF text, and at 0.99.3, which changed how `build plan` writes requirements.

| Measure | Threshold |
|---|---|
| Human compliance time / human time on the CR | ≤ 20% |
| Pull requests with no code in them | ≤ 1 |
| Closing step: implementation PR merged → CR completed | ≤ 1 hour |

## How it is measured

- **Human minutes.** The ContourLab session asks the owner at each CR's close for two numbers: the minutes spent on the CR in all, and the minutes of those spent on compliance. Compliance means reading the impact analysis, approving the design, reviewing DHF changes and signing. Reading code and making product decisions are not compliance. Text the agent writes is not counted. The session sends both numbers to the MedHarness session, which adds the row here.
- **The guard columns** come from the CR's merged PRs: `scripts/cr_cost.py` and `gh pr view --json files`.
- Nothing is recorded in the DHF. This is a measure of the tool, not evidence of the product.

## Baseline before the count

There is no human-time data from before 0.99.1. From the 18 CRs completed between 2026-10 and 0.99.0 (CR-018 to CR-035):

- The DHF share of changed lines has a median of 66%. It is recorded as an observation and is not a threshold: the agent writes that text, and a small CR still needs a full CR item.
- Most CRs had exactly one PR with no code (the "complete CR-n" PR). CR-019 and CR-027 had two each.

## Log

| CR | MedHarness | Human min. | Compliance min. | Share | No-code PRs | Closing (h) | Within |
|----|-----------|-----------|-----------------|-------|-------------|-------------|--------|
| CR-036 (pin to 0.99.1) | 0.99.1 | 40 | 10 | 25% | 1 | 0.3 | No: share over 20%. Before the reset, not counted |
| CR-038 (pin to 0.99.2) | 0.99.2 | 20 | 8 | 40% | — | — | No: share over 20%. Before the reset, not counted |
