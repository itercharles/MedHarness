# Design: one reason for a design and the requirements it implements (#684)

Status: accepted by the owner, 2026-12-24 (both decisions as recommended); implemented.

## The problem

A changed file reaches the designs that describe it and every requirement they implement. Each needs its own reason on the CR. When the change does not touch a design at all, the same thought is written once for the design and again for each of its requirements. In ContourLab's CR-104 one formatting function asked for 18 reasons.

## What ContourLab shows

89 CRs on `main` (2026-12-24) carry 1,084 reasons for unchanged items, about 20,400 words.

| Reasons | Count | Share |
|---|---|---|
| For a requirement whose design is also listed as unchanged | 254 | 23% |
| of these, with a risk control linked directly to the requirement | 171 | 16% |
| For a requirement whose design the CR changed | 104 | 10% |

- **The saving is at most a quarter**, in reasons and in words (about 5,000). In the last 15 CRs it is 84 of 226 reasons (37%). CR-104 would go from 18 to 9.
- **The real saving is lower.** Some of those reasons say something the design's does not. CR-110 gives for SRS-062: "The plot is not changed; what stays selected is in SRS-059."

Limits: one project, and mostly records written by an agent. It counts reasons that could be shared, not ones the author would share.

## Proposal

An `unchanged` entry for a design item may name the requirements its reason also covers:

```yaml
reviewed_items: [SWDD-024, SRS-063, SRS-064]
impact_analysis:
  unchanged:
    - id: SWDD-024
      covers: [SRS-063, SRS-064]
      reason: Goal evaluation and protocols do not read the function that changed.
```

- **Every item stays named.** `reviewed_items` still lists all three. What a change reaches, and SRS-010, stay as they are.
- **Only what the design implements.** `covers` on an item that is not a design, or naming an item that design does not link to, fails.
- **Only an unchanged design.** `covers` on a design the branch changed fails: that is when its requirements need a look of their own.
- **The author writes it.** The update that `verify impact` prints still gives each item its own `TODO`, so nothing is covered by pasting. The finding for a missing reason mentions `covers` when the design is listed.
- **The reviewer judges it.** The design review prompt asks whether the reason holds for each item covered.

Records written today stay valid.

## What it gives up

A constant goes from 2 to 3. The design says "multiplies by a constant" and still holds; the requirement says 2 and does not. Today the author must write a sentence about that requirement. With `covers` they only have to type its ID. The requirement is still named in front of the reviewer, but a careless author has one less moment to notice.

## Not proposed

- **Covering without listing.** A reason on the design that silently settles its requirements is the omission SRS-010 exists to stop.
- **One reason for any group of items.** It would also have shortened CR-090, where 35 items carry the same sentence, but it lets one line settle a whole change.

## Requirements and tests

- A new SRS, high risk, for the four rules above, with a test point each and a case in `build validation`.
- Interface tests: the example passes; each misuse fails and names the item; a covered item missing from `reviewed_items` still fails; a `TODO` reason still fails.
- `docs/ai-workflow.md`, `docs/trust.md`, both prompts and the CHANGELOG. The prompts cannot be tested; run `build plan --prompt` on the demo project and read it.

## Decisions

1. Add `covers` as described, for a saving of at most a quarter? **Recommended: yes.** It is a small change and the records get shorter where the repetition is pure.
2. May it cover a requirement that has its own risk control? **Recommended: yes.** Excluding them leaves 83 of 1,084 reasons (8%), too little to be worth a new rule. If you would rather keep a separate reason for those, I recommend not building this at all.
