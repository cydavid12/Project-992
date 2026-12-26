#!/bin/bash
# The parts of tools/make_app_mac.sh that need no Mac: how a start is judged, and what may be packed.
set -uo pipefail; cd "$(dirname "$0")/.."; T=$(mktemp -d); trap 'rm -rf "$T"' EXIT; n=0; bad=0
ok() { n=$((n+1)); [ "$1" = "$2" ] || { bad=$((bad+1)); echo "FAIL $3: $(cat "$T/out")"; }; }
try() { printf "$1" > "$T/log"; printf "$2" > "$T/j"; tools/read_start.sh "$T/log" "$T/j" "$3" > "$T/out"; }
J='{\n  "alpha": 1.0,\n  "app_mb": 2800,\n  "fps": 29.5,\n  "preset": "balanced",\n  "scale": 0.67,\n  "moved_m": 410.2,\n  "opened_after_s": 21.0\n}\n'
try 'P992 selftest ok\nERROR: harmless\n' "$J" 0; ok $? 0 "a good start"; grep -q "alpha 1.0, picture after 21.0 s, 29.5 pictures per second (preset balanced, scale 0.67), 410.2 m.*2800 MB, 1 engine" "$T/out"; ok $? 0 "its line"
try 'P992 selftest ok\n' "${J/29.5/11.2}" 0; ok $? 0 "a slow start runs"; grep -q "11.2 pictures per second, SLOWER THAN THE GOAL OF 30 (preset" "$T/out"; ok $? 0 "and says that it is slow"
try 'P992 selftest STOP the car did not drive\n' "$J" 3; ok $? 1 "the app says no"; grep -q "^STOP the car did not drive$" "$T/out"; ok $? 0 "its reason"
try 'SCRIPT ERROR: x\nP992 selftest ok\n' "$J" 0; ok $? 1 "a script error"
try 'x\n' '' 0; ok $? 1 "no result"; try 'x\n' '' 134; ok $? 1 "a crash"; grep -q "signal 6" "$T/out"; ok $? 0 "its signal"
for c in 124 142; do try 'x\n' '' $c; grep -q "did not end" "$T/out"; ok $? 0 "a hang ($c)"; done
try 'P992 ERROR the city miami is not in the app\n' '' 2; grep -q "code 2: P992 ERROR" "$T/out"; ok $? 0 "a refusal"
for f in tools/*.sh native/build.sh; do bash -n $f; ok $? 0 "$f reads"; grep -nE 'declare -A|mapfile|readarray|\$\{[a-z]+(,,|\^\^)\}|&>>' tools/make_app_mac.sh tools/read_start.sh tools/plug_in.sh native/build.sh > "$T/out"; ok $? 1 "bash 3.2 only"; done
python3 tools/pack_check.py selftest || bad=$((bad+1))
echo "P992 make_app: $n checks, $bad failed"; exit $((bad > 0))
