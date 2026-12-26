#!/usr/bin/env bash
# Builds the README's demo in ./pump-demo: a made-up infusion pump, a branch where an agent drafted the
# records of a new feature, and three that raise the pump's rate limit.
# Needs git and medharness on the PATH. Makes no network call and uses no AI.
set -Eeuo pipefail
dir="${1:-pump-demo}"
[ -e "$dir" ] && { echo "$dir already exists: remove it or pass another name" >&2; exit 1; }
mkdir "$dir" && cd "$dir"
exec 3>&1 >/dev/null 2>setup.log
trap 'echo "setup failed, see $dir/setup.log" >&3' ERR

mh() { medharness "$@"; }
set_item() { mh item update "$1" --data "$2"; }
save() { git add -A; git commit -qm "$1"; }

git init -q -b main
git config user.name "Demo"; git config user.email "demo@example.com"
printf 'setup.log\nout/\nartifacts/\n__pycache__/\n.pytest_cache/\n' >> .git/info/exclude
mh init
rm DHF/items/*/CR-001.yaml DHF/items/*/REL-001.yaml DHF/items/*/DEF-001.yaml DHF/items/*/SOUP-001.yaml

set_item UC-001 '{"title": "Give a fluid at a set rate", "content": "A nurse sets an infusion rate and the pump delivers it."}'
set_item CRS-001 '{"title": "Deliver at the set rate", "content": "Clinicians need the pump to deliver fluid at the rate they set.", "verification_method": ["Test"], "verification_criteria": "A clinician sets a rate and the pump delivers it."}'
set_item SYS-001 '{"title": "Limit the infusion rate", "content": "The system shall refuse an infusion rate above 1200 mL/h.", "verification_criteria": "A rate above 1200 mL/h is refused.", "testing": "T1: the pump refuses 1201 mL/h"}'
set_item SRS-001 '{"title": "Maximum rate is 1200 mL/h", "content": "The software shall reject a requested rate above 1200 mL/h.", "verification_method": ["Test"], "verification_criteria": "1200 is accepted and 1201 is rejected.", "testing": "T1: 1200 mL/h is accepted\nT2: 1201 mL/h is rejected"}'
set_item MODULE-001 '{"title": "Rate control", "content": "Checks and applies the requested infusion rate.", "paths": ["src/rate_control/"]}'
set_item SWDD-001 '{"title": "Rate check", "content": "set_rate compares the request with MAX_RATE, 1200, and raises ValueError above it."}'
set_item SYSARCH-001 '{"title": "Pump controller", "content": "One controller process holds the rate control module."}'
set_item RISK-001 '{"title": "Over-infusion", "hazard": "Fluid is delivered too fast", "cause": "A rate above the safe maximum is accepted", "effect": "Fluid overload"}'
set_item RCM-001 '{"title": "Rate limit", "content": "The pump refuses a rate above the safe maximum."}'

mkdir -p src/rate_control
cat > src/rate_control/rate.py <<'PY'
MAX_RATE = 1200  # mL/h


def set_rate(requested: float) -> float:
    if requested > MAX_RATE:
        raise ValueError(f"{requested} mL/h is above the maximum")
    return requested
PY
printf '[pytest]\npythonpath = src\n' > pytest.ini
save "Infusion pump: rate limit"

raise_limit() { sed -i.bak 's/MAX_RATE = 1200/MAX_RATE = 1500/' src/rate_control/rate.py; rm src/rate_control/rate.py.bak; }

# 1. The agent changes one number and says nothing.
git checkout -q -b 1-code-only
raise_limit
save "Allow faster infusion"

# 2. The agent opens a change request and updates the requirement and design, but says there is no risk impact.
git checkout -q -b 2-incomplete main
raise_limit
mh item create --type CR --data '{"title": "Raise the maximum infusion rate to 1500 mL/h", "description": "Allow rates up to 1500 mL/h.", "justification": "Emergency departments ask for faster infusion.", "priority": "High", "status": "new"}'
set_item SRS-001 '{"title": "Maximum rate is 1500 mL/h", "content": "The software shall reject a requested rate above 1500 mL/h.", "verification_criteria": "1500 is accepted and 1501 is rejected.", "testing": "T1: 1500 mL/h is accepted\nT2: 1501 mL/h is rejected"}'
set_item SYS-001 '{"content": "The system shall refuse an infusion rate above 1500 mL/h.", "verification_criteria": "A rate above 1500 mL/h is refused.", "testing": "T1: the pump refuses 1501 mL/h"}'
set_item SWDD-001 '{"content": "set_rate compares the request with MAX_RATE, 1500, and raises ValueError above it."}'
record() { # $1 = risk dimension
cat <<JSON
{"affected_items": ["SYS-001", "SRS-001", "SWDD-001"], "reviewed_items": ["CRS-001", "SYSARCH-001"], "impact_analysis": {
 "assumptions": ["the pump hardware can deliver 1500 mL/h"],
 "anchors": [{"id": "SYS-001", "evidence": "it states the maximum rate"}],
 "unchanged": [{"id": "CRS-001", "reason": "it asks for the set rate and names no limit"}, {"id": "SYSARCH-001", "reason": "the same module still holds the check"}], "created": [],
 "dimensions": [
  {"dimension": "product", "verdict": "not_required", "reason": "the intended use does not change"},
  {"dimension": "requirements", "verdict": "required", "reason": "the maximum rate changes", "items": ["SYS-001", "SRS-001"]},
  {"dimension": "architecture", "verdict": "not_required", "reason": "no component is added or moved"},
  $1,
  {"dimension": "soup", "verdict": "not_required", "reason": "no third-party component changes"},
  {"dimension": "test", "verdict": "required", "reason": "both boundary values move with the limit"},
  {"dimension": "regulatory", "verdict": "not_required", "reason": "no regulatory scope changes"},
  {"dimension": "security", "verdict": "not_required", "reason": "no data or interface is exposed"},
  {"dimension": "usability", "verdict": "not_required", "reason": "the screen does not change"}]}}
JSON
}
record '{"dimension": "risk", "verdict": "not_required", "reason": "only a limit value changes"}' | mh item update CR-001 --data -
save "CR-001: raise the maximum rate"

# 3. The finished change: the risk and its control were looked at and updated.
git checkout -q -b 3-complete
set_item RISK-001 '{"cause": "A rate above the safe maximum, now 1500 mL/h, is accepted"}'
set_item RCM-001 '{"content": "The pump refuses a rate above the safe maximum, 1500 mL/h."}'
record '{"dimension": "risk", "verdict": "required", "reason": "a higher limit shortens the time to fluid overload", "items": ["RISK-001", "RCM-001"]}' | mh item update CR-001 --data -
set_item CR-001 '{"affected_items": ["SYS-001", "SRS-001", "SWDD-001", "RISK-001", "RCM-001"], "affected_risk_items": ["RISK-001", "RCM-001"]}'
save "CR-001: assess the risk of the higher limit"

# 4. A new feature, asked for in one sentence. The records are as a coding agent drafted them from `build plan --prompt`.
git checkout -q -b 4-drafted main
mh item create --type CR --data '{"title": "Log every rate change", "description": "Log every rate change, so the service team can see what happened.", "justification": "The service team cannot tell afterwards which rates were set.", "priority": "Medium"}'
mh item transition CR-002 design
save "Open the change request"
mh item create --type CRS --data '{"title": "See past rate changes", "content": "Service staff need to see which rates were set, and when.", "derives_from": ["UC-001"], "user_group": "Engineering", "priority": "Medium", "verification_method": ["Test"], "verification_criteria": "Service staff can read back the rates that were set."}'
mh item create --type SYS --data '{"title": "Keep a log of rate changes", "content": "The system shall log each accepted rate change with its time, the previous rate and the new rate.", "category": "Functional", "satisfies": ["CRS-002"], "verification_method": ["Test"], "verification_criteria": "Each accepted change can be read back from the log."}'
mh item create --type SRS --data '{"title": "Log the last 1000 rate changes", "content": "The software shall keep the last 1000 rate changes, oldest first. A refused rate shall not be logged.", "derives_from": ["SYS-002"], "testing": "T1: a change is logged with its time, old rate and new rate\nT2: the 1001st change drops the oldest\nT3: a refused rate is not logged", "verification_method": ["Test"], "verification_criteria": "All three test points pass."}'
mh item create --type SWDD --data '{"title": "Rate log", "content": "RateLog holds the entries in a deque with maxlen 1000. change_rate calls set_rate first, so a refused rate raises before anything is logged.", "implements": ["SRS-002"], "module": ["MODULE-001"], "paths": ["src/rate_control/log.py"]}'
set_item SYSARCH-001 '{"content": "One controller process holds the rate control module, which keeps the rate log in memory.", "design": ["SYS-001", "SYS-002"]}'
cat <<'JSON' | mh item update CR-002 --data -
{"affected_items": ["CRS-002", "SYS-002", "SRS-002", "SWDD-002", "SYSARCH-001"], "reviewed_items": ["UC-001", "SYS-001", "SRS-001", "SWDD-001"], "affected_risk_items": [],
 "implementation_notes": "Each accepted rate change is logged with its time, the old rate and the new rate. The service team reads the log afterwards. The rate control module gains one file; the rate check does not change.",
 "impact_analysis": {
 "assumptions": ["the log is read by service staff and never controls the pump"],
 "anchors": [{"id": "SYSARCH-001", "evidence": "the rate control module applies every requested rate"}],
 "unchanged": [{"id": "UC-001", "reason": "the nurse sets the rate as before"}, {"id": "SYS-001", "reason": "the limit stays as it is"}, {"id": "SRS-001", "reason": "the same rates are accepted and refused"}, {"id": "SWDD-001", "reason": "set_rate is called and not changed"}],
 "created": [{"id": "CRS-002", "reason": "no existing need covers looking back"}, {"id": "SYS-002", "reason": "no system requirement mentions a log"}, {"id": "SRS-002", "reason": "the length of the log is a software decision"}, {"id": "SWDD-002", "reason": "logging before the check would record refused rates"}],
 "dimensions": [
  {"dimension": "product", "verdict": "required", "reason": "service staff gain a record to read", "items": ["CRS-002"]},
  {"dimension": "requirements", "verdict": "required", "reason": "the log needs its own requirements", "items": ["SYS-002", "SRS-002"]},
  {"dimension": "architecture", "verdict": "required", "reason": "the module now keeps state in memory", "items": ["SYSARCH-001"]},
  {"dimension": "risk", "verdict": "not_required", "reason": "the log is written after the limit check and controls nothing"},
  {"dimension": "soup", "verdict": "not_required", "reason": "only the standard library is used"},
  {"dimension": "test", "verdict": "required", "reason": "the log has three new test points", "items": ["SRS-002"]},
  {"dimension": "regulatory", "verdict": "not_required", "reason": "the intended use does not change"},
  {"dimension": "security", "verdict": "not_required", "reason": "no patient data is logged"},
  {"dimension": "usability", "verdict": "not_required", "reason": "the nurse sees no difference"}]}}
JSON
mh item transition CR-002 develop
save "CR-002: draft the design"
cat > src/rate_control/log.py <<'PY'
from collections import deque
from datetime import datetime, timezone

from rate_control.rate import set_rate


class RateLog:
    def __init__(self) -> None:
        self.entries = deque(maxlen=1000)

    def change_rate(self, old: float, requested: float) -> float:
        new = set_rate(requested)
        self.entries.append((datetime.now(timezone.utc), old, new))
        return new
PY
mkdir -p tests
cat > tests/test_rate.py <<'PY'
import pytest

from rate_control.log import RateLog
from rate_control.rate import set_rate


@pytest.mark.dhf_links("SRS-001")
@pytest.mark.dhf_testing("T1")
def test_the_limit_is_accepted():
    assert set_rate(1200) == 1200


@pytest.mark.dhf_links("SRS-001")
@pytest.mark.dhf_testing("T2")
def test_above_the_limit_is_rejected():
    with pytest.raises(ValueError):
        set_rate(1201)


@pytest.mark.dhf_links("SYS-001")
@pytest.mark.dhf_testing("T1")
def test_the_pump_refuses_a_rate_above_the_limit():
    with pytest.raises(ValueError):
        RateLog().change_rate(1200, 1201)


@pytest.mark.dhf_links("SRS-002")
@pytest.mark.dhf_testing("T1")
def test_a_change_is_logged():
    log = RateLog()
    log.change_rate(100, 200)
    assert log.entries[0][1:] == (100, 200) and log.entries[0][0].tzinfo


@pytest.mark.dhf_links("SRS-002")
@pytest.mark.dhf_testing("T2")
def test_the_oldest_is_dropped():
    log = RateLog()
    for rate in range(1001):
        log.change_rate(0, rate)
    assert len(log.entries) == 1000 and log.entries[0][2] == 1


@pytest.mark.dhf_links("SRS-002")
@pytest.mark.dhf_testing("T3")
def test_a_refused_rate_is_not_logged():
    log = RateLog()
    with pytest.raises(ValueError):
        log.change_rate(0, 1201)
    assert not log.entries
PY
mh item transition CR-002 completed
save "CR-002: log every rate change"

git checkout -q main
cat >&3 <<TXT
Ready.
  cd $dir

What an agent drafted for a one-sentence request, checked against the code:
  git diff --stat main 4-drafted -- DHF/
  git checkout 4-drafted
  medharness verify impact --cr CR-002 --since-ref main

What another agent left out:
  git checkout 2-incomplete
  medharness verify impact --cr CR-001 --since-ref main
TXT
