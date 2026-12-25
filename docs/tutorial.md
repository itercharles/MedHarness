# Ten-minute tutorial

Change one requirement, watch `verify impact` refuse it, and fix what it names until it passes. No AI, no CI.

## Set up
Python 3.11 or newer, and git. `init` writes `DHF/` with a sample item of each type, so
the sample change request is `CR-001` and yours is `CR-002`.

```bash
pip install medharness
mkdir dose-app && cd dose-app
git init -b main
medharness init
git add -A && git commit -m "Start the DHF"
git checkout -b develop/CR-002
```

```bash
medharness item create --type CR --data '{"title": "Scale the dose by a calibration factor", "description": "The computed dose is multiplied by the device calibration factor.", "justification": "Devices drift; an uncalibrated dose is wrong.", "priority": "High", "status": "new"}'
medharness item update SRS-001 --data '{"content": "The software shall multiply the computed dose by the device calibration factor before it is shown."}'
```

## Run the check
```bash
medharness verify impact --cr CR-002 --since-ref main
```

It exits 1 and says on stderr what the branch did that the CR does not account for, with
a `Fix:` line under each:

```text
WARN [impact] SYS-001: SRS-001 changed under it, and CR-002 names none of its risk controls (RCM-001) or their risks. List those the change touches in `affected_risk_items`; link a control to the requirement below that carries it out.
WARN [impact] SRS-001: changed what it requires but its `testing` points did not. Edit the point whose expectation changed, or add the next `T<n>` for a new case.
FAIL [impact] CR-002: the branch changes SRS-001 since main, which it does not list in affected_items.
FAIL [impact] SWDD-001: depends on SRS-001, which this branch changes, but is neither changed nor listed in CR-002's reviewed_items.
FAIL [impact] CR-002: has no `impact_analysis`: what was assessed across the nine dimensions, and why.
FAIL [impact] CR-002: SRS-001 changed but its parent SYS-001 is neither changed nor in `reviewed_items`.
```

Under them it prints one `item update` command that answers all of it, with `TODO` for each verdict and reason. On your
own change, complete that and run it once; the check refuses a `TODO` left in. The steps below do the same by hand, to show what each part is for.

## Fix it, one finding at a time
**1. Follow the requirement in the design.** What implements a changed requirement must change too, or be declared unaffected.
```bash
medharness item update SWDD-001 --data '{"content": "The dose calculation multiplies its result by the device calibration factor before returning it to the display."}'
```
**2. List what changed.** The CR must name every item the branch edits (now SRS-001 and SWDD-001), so no change goes unnoticed.
```bash
medharness item update CR-002 --data '{"affected_items": ["SRS-001", "SWDD-001"]}'
```
**3. Record the analysis.** A reviewer sees what you looked at and what you left alone, across nine dimensions.
```bash
medharness item update CR-002 --data - <<'EOF'
{"impact_analysis": {
 "assumptions": ["the calibration factor is a device setting that is already available"],
 "anchors": [{"id": "SRS-001", "evidence": "the dose requirement is where the factor is applied"}],
 "unchanged": [{"id": "SYS-001", "reason": "the system requirement still holds after the change"},
               {"id": "RCM-001", "reason": "the control still applies to a calibrated dose"}], "created": [],
 "dimensions": [
  {"dimension": "product", "verdict": "not_required", "reason": "the intended use does not change"},
  {"dimension": "requirements", "verdict": "required", "reason": "the dose requirement changes", "items": ["SRS-001"]},
  {"dimension": "architecture", "verdict": "not_required", "reason": "no component is added or moved"},
  {"dimension": "risk", "verdict": "not_required", "reason": "a wrong factor gives a wrong dose, which RISK-001 covers and RCM-001 still controls"},
  {"dimension": "soup", "verdict": "not_required", "reason": "no third-party component changes"},
  {"dimension": "test", "verdict": "not_required", "reason": "the existing tests still apply"},
  {"dimension": "regulatory", "verdict": "not_required", "reason": "no regulatory scope changes"},
  {"dimension": "security", "verdict": "not_required", "reason": "no data or interface is exposed"},
  {"dimension": "usability", "verdict": "not_required", "reason": "what the user sees is unchanged"}]}}
EOF
```
**4. Review the parent and its risk control.** The check said that SRS-001's parent, SYS-001, is neither changed nor reviewed, and warned that the change names none of SYS-001's risk controls. Name what you looked at.
```bash
medharness item update CR-002 --data '{"reviewed_items": ["SYS-001", "RCM-001"], "affected_risk_items": ["RISK-001", "RCM-001"]}'
```
## It passes
```bash
medharness verify impact --cr CR-002 --since-ref main
```
```text
WARN [impact] SRS-001: changed what it requires but its `testing` points did not. Edit the point whose expectation changed, or add the next `T<n>` for a new case.
PASS [impact] CR-002: its impact record holds for the branch.
```
The `WARN` that is left reminds you that the requirement's test points may need to follow the change; it does not block.

Next: close a change, release it and sign it, in a project of your own: [first-project.md](first-project.md).
The AI stages write this record for you: [ai-workflow.md](ai-workflow.md). The checks on every pull
request: [ci.md](ci.md). How far to trust them: [trust.md](trust.md).
