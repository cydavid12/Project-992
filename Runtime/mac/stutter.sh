#!/bin/bash
# Smoothness and the new speed cuts on the Mac, one command, about 20 minutes, windows in view, nothing else drawing:
#   caffeinate -d -s Runtime/mac/stutter.sh [folder]
# 1. every new switch by itself at four places (times per switch), 2. two drives of five minutes, by day and by night, over the causeway and through Brickell: every late frame says what it held.
# Results: <folder>/switches/profile.md, <folder>/drive_*.log, <folder>/summary.txt. A step that hangs is stopped and the next one goes on.
set -u; cd "$(dirname "$0")/../.."; OUT=${1:-$PWD/cache/mac/stutter}; mkdir -p "$OUT"; G=${GODOT:-godot}
T=$(command -v gtimeout || command -v timeout || true); lim() { local s=$1; shift; if [ -n "$T" ]; then "$T" "$s" "$@"; else "$@"; fi; }
run() { local name=$1 s=$2; shift 2; lim "$s" "$G" --path Runtime/app --audio-driver Dummy -- --world=miami "$@" > "$OUT/$name.log" 2>&1; echo "$name exit $?" | tee -a "$OUT/summary.txt"; }
: > "$OUT/summary.txt"
run switches 600 --profile --spots=ocean-day,ocean-night,ocean-rain,brickell --switches=new --limit=480 --out="$OUT/switches"
run drive_day 480 --window --endurance=5 --km=4.6 --preset=balanced --time=2026-12-18T10:00
run drive_night 480 --window --endurance=5 --km=10.6 --preset=balanced --time=2026-12-18T21:00
{ for f in drive_day drive_night; do echo "== $f"; grep -c "P992 hitch" "$OUT/$f.log" | sed 's/$/ frames over 120 ms/'; grep "P992 hitch" "$OUT/$f.log" | sort -t' ' -k3 -n -r | head -25; tail -1 "$OUT/$f.log"; done
  echo "== errors"; grep -h -E "Updating buffers is forbidden|SCRIPT ERROR|SHADER ERROR|waiting for fence" "$OUT"/*.log | sort | uniq -c; } >> "$OUT/summary.txt"
cat "$OUT/summary.txt"; echo "times per switch: $OUT/switches/profile.md"
