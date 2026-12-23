# Design: risk controls above a changed requirement (#621)

Status: accepted by the owner, 2026-12-23 (all three decisions as recommended); implemented.

## The problem

RISK-001 is mitigated by RCM-001, which `implements` SYS-001. SRS-001 derives from SYS-001 and states the limit in software. A branch raises the limit in SRS-001 and the code; the CR lists SYS-001 as reviewed and says `risk: not_required`. `verify impact` passes and never names RCM-001 or RISK-001. When SYS-001 itself changes, the gate names both and fails.

There are two causes:
1. **The check looks one link up.** SRS-009 asks for the controls of an item the branch changed, not of its parent.
2. **The exact link cannot be written.** RCM `implements` accepts only a SYS, so a control carried out by one software requirement can only point at that requirement's parent.

## What ContourLab shows

ContourLab `main`, 2026-12-23: 26 risk controls, and 57 CRs that have an impact record and changed DHF items. Each CR's record was replayed against the DHF as that CR left it. "Named" means the control is in `affected_risk_items` or `reviewed_items`, or changed.

**The second cause is real.** 17 of the 26 controls name an SRS in their text, for example RCM-020 ("SRS-059"), because the link is refused. 44 of 59 SRS items sit under a SYS that has a control.

| Option | CRs affected | Findings | What they are like |
|---|---|---|---|
| Every control above a changed requirement | 9 | 20 | Mostly neighbours: controls of the same SYS that guard something else |
| The same, starting from design items (SWDD) too | 16 | 57 | Noise |
| One line per parent, only when the CR names none of its controls or risks | 5 | 7 | The CR did not consider that parent's risks at all |
| Direct SRS links, taking the SRS IDs in the control texts as the links | 3 | 3 | The control of the changed requirement itself |

**Direct links are the precise answer.** They match 15 pairs of a changed SRS and its control. The CR had already named the control in 12 of them, so people treat these as relevant. The other three are the cases the gate should stop.

Limits of the numbers: one project; links guessed from text; whether a finding is relevant is judged from the items, not by their author.

## Proposal

### 1. A risk control may also name the software requirement that carries it out

- RCM `implements` accepts SYS and SRS (`target_types` in the default `rcm.yaml`).
- The link to a SYS stays required. Without it, a change to the SYS would no longer reach the control. The SRS link is added beside it.
- **No gate code changes.** The existing checks follow typed links. Tried on 0.101.3 with this configuration, the case above fails with three errors, naming RCM-001 and RISK-001.
- An existing DHF stays valid, because nothing new is required.

This makes an existing blocking check reach further, but only where a project writes the link.

### 2. Warn when a CR considers none of the risk controls above its change

For projects that have not written those links, `verify impact` and `build plan` add one warning per parent:

```text
WARN [impact] SYS-001: SRS-001 changed under it, and the CR names none of its risk controls (RCM-001) or their risks. List those the change touches in `affected_risk_items`; link a control to the requirement below that carries it out.
```

It is given when all of these hold:
- the branch creates or updates a requirement (a CRS, SYS or SRS); a deleted one no longer says what was above it, and the existing parent check leaves it out too;
- a requirement above it, at any distance, did not change and has a risk control;
- the CR names none of that requirement's controls or the risks they mitigate;
- at least one of those controls has no link to a requirement below that one. A control that names its SRS is judged by that link (part 1), so writing links makes the warning go away.

It never blocks. Listing the parent in `reviewed_items` does not silence it, because that is exactly how the case above passed.

With both parts and the links in place, ContourLab's 57 CRs would have had 3 stops and 5 warnings.

### 3. Tell the agent and the reader

- `build plan`'s prompt: when a change touches a requirement, look at the controls of the requirements above it; link a control to the SRS that carries it out.
- `docs/trust.md`: add the case to the seeded omissions, both with the SRS link (stopped) and without it (a warning). The count becomes 13 of 17.
- `docs/ai-workflow.md`, `DHF/README.md`'s link table and the CHANGELOG.

## Not proposed

- **Blocking on every control above a change.** 20 findings on 9 CRs, mostly about neighbours, teaches people to list IDs without reading them.
- **Starting from design items or code.** It triples the findings. A changed SWDD or file already obliges a look at its SRS.
- **Reading SRS IDs out of a control's text.** A mention is not a link.
- **Judging whether `risk: not_required` is true.** That stays with the reviewer.

## What still gets through

A control nobody linked to its SRS, on a parent where the CR names a different control, gives no warning: 4 of the 9 CRs above. This is the price of one quiet line per parent.

## Requirements and tests

- **SRS-009** (blocking, high risk): a new test point, an SRS changed under a control that names it fails and names the RCM and the RISK. `build validation` gets a case for it.
- **A new SRS** for the warning: given when nothing is named; not given when a control or its risk is named, when the parent changed, or when every control names an SRS; the exit code stays 0.
- **Seeded project:** the two omissions above.
- **By hand:** the prompt text cannot be tested. Run `build plan --prompt` on the demo project and read what it asks for.

## Decisions

1. Accept SRS links on a risk control, with the SYS link still required? **Recommended: yes.**
2. Add the warning, one line per parent and only when the CR names nothing? **Recommended: yes.**
3. Ask ContourLab to add the SRS links its 17 control texts already describe, in one CR after the release? **Recommended: yes;** without them ContourLab gets only the warning.
