# Your first project, to a signed release

From an empty DHF to a signed release of a very small product: a function that says whether a patient has a fever.
No AI, no CI. If you only want to see the check refuse a change, do the
[ten-minute tutorial](tutorial.md) first.

You need Python 3.11 or newer, git, and `ssh-keygen` for the last step.

## 1. Start empty

`medharness` and `pytest` go in the same environment: a pytest plugin in the package links each test to its requirement.

```bash
pip install medharness pytest
mkdir temp-alarm && cd temp-alarm
git init -b main
medharness init
rm DHF/items/*/*.yaml        # the samples
```

## 2. Write the design

Parents come first, because a link to an item that does not exist is refused. Which fields a type has, and their values, are in the
[item fields](configuration.md#item-fields).

```bash
medharness item create --type UC --data '{"title": "Watch one patient", "content": "A nurse watches the temperature of one patient on a bedside screen."}'
medharness item create --type CRS --data '{"title": "Warn of fever", "content": "The nurse is warned when the patient has a fever.", "derives_from": ["UC-001"], "verification_criteria": "A nurse sees the alarm.", "verification_method": ["Test"]}'
medharness item create --type SYS --data '{"title": "Fever alarm", "content": "The system shall raise an alarm at 38.0 C or more.", "category": "Functional", "satisfies": ["CRS-001"], "verification_criteria": "The alarm is raised at the limit.", "verification_method": ["Test"]}'
medharness item create --type SYSARCH --data '{"title": "One process", "content": "A single Python process reads the sensor and decides.", "design": ["SYS-001"]}'
medharness item create --type SRS --data '{"title": "Compare with the limit", "content": "is_fever returns true from 38.0 C upward, and false below.", "derives_from": ["SYS-001"], "testing": "T1: 37.9 gives no alarm.\nT2: 38.0 gives an alarm.", "verification_criteria": "Both test points pass.", "verification_method": ["Test"]}'
medharness item create --type MODULE --data '{"title": "Alarm module", "content": "Decides whether to alarm.", "paths": ["src/"]}'
medharness item create --type SWDD --data '{"title": "is_fever", "content": "is_fever(temp) returns temp >= 38.0.", "implements": ["SRS-001"], "module": ["MODULE-001"]}'
medharness item create --type RISK --data '{"title": "Missed fever", "hazard": "No alarm for a patient with a fever.", "cause": "Wrong limit.", "effect": "Late treatment.", "severity_pre": "S4", "probability_pre": "P3", "severity_post": "S4", "probability_post": "P1", "risk_acceptability": "Acceptable"}'
medharness item create --type RCM --data '{"title": "Alarm at the limit", "content": "The alarm is raised at the fever limit.", "mitigates": ["RISK-001"], "implements": ["SYS-001", "SRS-001"]}'
medharness verify dhf --strict
```

`paths` on the MODULE is what lets a changed source file reach its requirement. Without it, code is not checked.

## 3. Write the code and its test

```bash
mkdir src tests
printf 'def is_fever(temp):\n    return temp >= 38.0\n' > src/alarm.py
printf '[pytest]\npythonpath = src\n' > pytest.ini
cat > tests/test_alarm.py <<'EOF'
import pytest
from alarm import is_fever

@pytest.mark.dhf_links("SRS-001")
@pytest.mark.dhf_testing("T1", "T2")
def test_the_limit():
    assert not is_fever(37.9)
    assert is_fever(38.0)
EOF
pytest --junit-xml=test-results/junit.xml
medharness verify tests --strict --junit test-results
git add -A && git commit -m "First design, code and test"
```

The test names only SRS-001. SYS-001 and CRS-001 are covered through it.

## 4. Make a change

Always on a branch named after the change request: the check compares the branch with `main`, and does not see work
already committed there.

```bash
git checkout -b develop/CR-001
medharness item create --type CR --data '{"title": "Lower the fever limit to 37.5", "description": "Raise the alarm from 37.5 C.", "justification": "Clinicians ask for an earlier warning.", "priority": "High"}'
medharness item transition CR-001 design
medharness item update SYS-001 --data '{"content": "The system shall raise an alarm at 37.5 C or more."}'
medharness item update SRS-001 --data '{"content": "is_fever returns true from 37.5 C upward, and false below.", "testing": "T1: 37.4 gives no alarm.\nT2: 37.5 gives an alarm."}'
medharness item update SWDD-001 --data '{"content": "is_fever(temp) returns temp >= 37.5."}'
```

`medharness verify impact --cr CR-001` now fails, and prints one command that records everything it asks for, with `TODO`
where you have to answer. Answered, it looks like this:

```bash
medharness item update CR-001 --data - <<'EOF'
{"affected_items": ["SRS-001", "SWDD-001", "SYS-001"],
 "reviewed_items": ["CRS-001", "RCM-001", "SYSARCH-001"],
 "affected_risk_items": ["RCM-001", "RISK-001"],
 "implementation_notes": "The fever limit moves from 38.0 to 37.5 C, so that the nurse is warned earlier.",
 "impact_analysis": {
  "assumptions": ["the sensor is accurate enough at 37.5 C"],
  "anchors": [{"id": "SYS-001", "evidence": "it states the limit that moves"}],
  "unchanged": [
    {"id": "CRS-001", "reason": "the nurse is still warned of a fever"},
    {"id": "RCM-001", "reason": "the alarm at the limit is still the control"},
    {"id": "SYSARCH-001", "reason": "one process still reads and decides"}],
  "created": [],
  "dimensions": [
    {"dimension": "product", "verdict": "not_required", "reason": "the intended use does not change"},
    {"dimension": "requirements", "verdict": "required", "reason": "the limit is stated in both requirements", "items": ["SYS-001", "SRS-001"]},
    {"dimension": "architecture", "verdict": "not_required", "reason": "no component is added or moved"},
    {"dimension": "risk", "verdict": "not_required", "reason": "a lower limit makes a missed fever less likely"},
    {"dimension": "soup", "verdict": "not_required", "reason": "no third-party component changes"},
    {"dimension": "test", "verdict": "required", "reason": "both test points move with the limit"},
    {"dimension": "regulatory", "verdict": "not_required", "reason": "the regulatory scope does not change"},
    {"dimension": "security", "verdict": "not_required", "reason": "no data or interface is exposed"},
    {"dimension": "usability", "verdict": "not_required", "reason": "the alarm looks and sounds the same"}]}}
EOF
medharness item transition CR-001 develop
```

Moving to `develop` needs `implementation_notes`, a few sentences on what changes and why. In a team, this is where the design is reviewed.

## 5. Build it, check it, close it

```bash
printf 'def is_fever(temp):\n    return temp >= 37.5\n' > src/alarm.py
sed -e 's/38.0/37.5/' -e 's/37.9/37.4/' tests/test_alarm.py > new.py && mv new.py tests/test_alarm.py
pytest --junit-xml=test-results/junit.xml
medharness verify impact --cr CR-001 --code-path src/
medharness verify tests --cr CR-001 --junit test-results
medharness item transition CR-001 completed
git add -A && git commit -m "CR-001: Lower the fever limit to 37.5"
git checkout main && git merge --squash develop/CR-001 && git commit -m "CR-001: Lower the fever limit to 37.5"
```

## 6. Release and sign

Signing is optional. A project without `approvers.yaml` stops after `build release`. The key made here is for practice;
[Signing a release](ci.md#signing-a-release) says which to use for a real one, and who signs what.

```bash
ssh-keygen -q -t ed25519 -N '' -f ../practice-key
cat > DHF/config/approvers.yaml <<EOF
- name: Ada Example
  principal: ada
  roles: [product-manager, system-architect, software-lead, risk-manager, quality-lead]
  keys:
  - $(cat ../practice-key.pub)
EOF
git add -A && git commit -m "Name the approver"
medharness build release --release 1.0.0 --out-dir artifacts --junit test-results --write
git add -A && git commit -m "Release 1.0.0"
medharness item approve --release 1.0.0 --key ../practice-key --yes
medharness verify approval --release 1.0.0
medharness item transition REL-001 approved
medharness item transition REL-001 released
medharness build approvals --release 1.0.0 --out-dir artifacts
git add -A && git commit -m "Sign and issue 1.0.0"
```

`artifacts/` now holds the specifications, the traceability reports, the test evidence, the SBOM and `approval-sheet.html`; its
`README.md` says what each file is. Leave out `--yes` to be shown the changes and asked before you sign.

Write `approvers.yaml` before `build release --write`. The release records the list, so a list changed later needs the release built and signed again.

Next: run the checks on every pull request ([ci.md](ci.md)), or let your agent do steps 2 to 5 ([agents.md](agents.md)).
