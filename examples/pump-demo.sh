#!/usr/bin/env bash
# Builds the README's demo in ./pump-demo: a made-up infusion pump, and three branches that raise its rate limit.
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
echo setup.log >> .git/info/exclude
mh init
rm DHF/items/*/CR-001.yaml DHF/items/*/REL-001.yaml DHF/items/*/DEF-001.yaml DHF/items/*/SOUP-001.yaml

set_item UC-001 '{"title": "Give a fluid at a set rate", "content": "A nurse sets an infusion rate and the pump delivers it."}'
set_item CRS-001 '{"title": "Deliver at the set rate", "content": "Clinicians need the pump to deliver fluid at the rate they set.", "verification_criteria": "A clinician sets a rate and the pump delivers it."}'
set_item SYS-001 '{"title": "Limit the infusion rate", "content": "The system shall refuse an infusion rate above 1200 mL/h.", "verification_criteria": "A rate above 1200 mL/h is refused.", "testing": "T1: the pump refuses 1201 mL/h"}'
set_item SRS-001 '{"title": "Maximum rate is 1200 mL/h", "content": "The software shall reject a requested rate above 1200 mL/h.", "verification_criteria": "1200 is accepted and 1201 is rejected.", "testing": "T1: 1200 mL/h is accepted\nT2: 1201 mL/h is rejected"}'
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

git checkout -q main
cat >&3 <<TXT
Ready. See what the agent left out:
  cd $dir
  git checkout 2-incomplete
  medharness verify impact --cr CR-001 --since-ref main
TXT
