#!/bin/bash
# The single final test run of Project 992. It runs once: the result is written to Handoff/FINAL-RESULT.md and a second run is refused.
#   Tools/final_run.sh               the final run (about 30 to 50 minutes on 4 cores; most of it is the tiny end-to-end render)
#   Tools/final_run.sh --rehearsal   the same steps, result in cache/final/REHEARSAL-RESULT.md; does not count as the final run
#   Tools/final_run.sh --no-render   leave out the end-to-end render (it is then reported as not-run-here); with --rehearsal only
# Every item ends as pass, fail or not-run-here. Nothing is retried and nothing is hidden: the logs stay in cache/final/logs/.
# Items that need the Mac are not run here; they are listed in the result for the owner to do by hand.
set -uo pipefail
here="$(cd "$(dirname "$0")" && pwd)"; root="$(dirname "$here")"; cd "$root"
rehearsal=0; render=1
for a in "$@"; do case "$a" in
  --rehearsal) rehearsal=1;; --no-render) render=0;;
  -h|--help) sed -n '2,7p' "$0" | cut -c3-; exit 0;;
  *) echo "unknown option $a (try --help)" >&2; exit 2;;
esac; done
result="$root/Handoff/FINAL-RESULT.md"
work="$root/cache/final"
if [ $rehearsal = 1 ]; then result="$work/REHEARSAL-RESULT.md"; else
  [ $render = 1 ] || { echo "--no-render is only allowed with --rehearsal: the final run is complete or it is not the final run." >&2; exit 2; }
  if [ -e "$result" ]; then
    echo "The final run has already been made: $result exists. It runs once and is never repeated." >&2
    echo "To try the steps without a record use: Tools/final_run.sh --rehearsal" >&2
    exit 3
  fi
fi
logs="$work/logs"; rm -rf "$logs" "$work/items.tsv" "$work/e2e"; mkdir -p "$logs"
started="$(date -u +%Y-%m-%dT%H:%M:%SZ)"; t0=$(date +%s)

python="$(command -v python3 || true)"
swift=""
for s in "$(command -v swift || true)" /opt/swift/usr/bin/swift "$(xcrun --find swift 2>/dev/null || true)"; do
  if [ -n "$s" ] && [ -x "$s" ]; then swift="$s"; break; fi
done
bpython=""
for b in "${BLENDER:-}" /Applications/Blender.app/Contents/MacOS/Blender "$HOME/Applications/Blender.app/Contents/MacOS/Blender" /opt/blender/blender; do
  [ -n "$b" ] && [ -x "$b" ] || continue
  for p in "$(dirname "$b")"/../Resources/5.1/python/bin/python3.* "$(dirname "$b")"/5.1/python/bin/python3.*; do
    if [ -x "$p" ] && [ "${p%-config}" = "$p" ]; then bpython="$p"; export BLENDER="$b"; break 2; fi
  done
done
limit() { if command -v timeout >/dev/null 2>&1; then timeout "$@"; else shift; "$@"; fi; }

# item <id> <seconds allowed> <title> -- command...     one line in items.tsv: id, result, seconds, title, note
item() {
  local id="$1" allowed="$2" title="$3"; shift 4
  local t=$(date +%s) rc=0
  limit "$allowed" "$@" >"$logs/$id.log" 2>&1 || rc=$?
  local r=pass note=""
  if [ $rc = 124 ]; then r=fail; note="stopped after the allowed $allowed s"; elif [ $rc != 0 ]; then r=fail; note="exit code $rc"; fi
  printf '%s\t%s\t%s\t%s\t%s\n' "$id" "$r" "$(( $(date +%s) - t ))" "$title" "$note" >>"$work/items.tsv"
  echo "$r  $id  ($(( $(date +%s) - t )) s)"
}
skip() { printf '%s\tnot-run-here\t0\t%s\t%s\n' "$1" "$2" "$3" >>"$work/items.tsv"; echo "not-run-here  $1  ($3)"; }

echo "Project 992 $([ $rehearsal = 1 ] && echo rehearsal || echo 'FINAL RUN'), started $started"

# 1. Swift tests, both packages at once, each in its own build folder.
if [ -n "$swift" ]; then
  item swift-core 2400 "Swift tests: core (clock, route, planner, events, storage)" -- "$swift" test --package-path "$root" --parallel &
  item swift-app 2400 "Swift tests: app logic (framing, timeline, sound, import, power)" -- "$swift" test --package-path "$root/MacApp" --parallel &
else
  skip swift-core "Swift tests: core (clock, route, planner, events, storage)" "no Swift here; install with Tools/setup-cloud.sh, or run on the Mac"
  skip swift-app "Swift tests: app logic (framing, timeline, sound, import, power)" "no Swift here; install with Tools/setup-cloud.sh, or run on the Mac"
fi

# 2. Python tests and checks, while Swift builds.
np="$python"; "$python" -c 'import numpy' 2>/dev/null || np="$bpython"
for f in "$root"/Tests/tools/test_*.py; do
  [ -f "$f" ] && item "py-$(basename "$f" .py)" 600 "Python tests: Tests/tools/$(basename "$f")" -- "$python" "$f"
done
if [ -n "$np" ]; then
  item py-motion 900 "Motion: numeric check of both example tracks" -- "$np" Motion/check.py Motion/examples/coast_circuit.json Motion/examples/city_stop.json
  if ls "$root"/cache/vegetation/*.npz >/dev/null 2>&1; then
    item py-vegetation 600 "Vegetation: measured sizes and scatter" -- "$np" World/vegetation_check.py
  else
    skip py-vegetation "Vegetation: measured sizes and scatter" "no prepared plant scans in cache/vegetation; see the header of World/vegetation_scans.py"
  fi
  item py-swiss-alps 600 "Swiss Alps: route, snow and pack data" -- "$np" Locations/swiss-alps/validate.py
  if ls "$root"/cache/audio/*.wav >/dev/null 2>&1; then
    item py-audio 900 "Sound: measured levels of the generated files" -- "$np" Audio/check.py
  else
    skip py-audio "Sound: measured levels of the generated files" "no generated sound in cache/audio; run Audio/synth.py --out cache/audio first"
  fi
else
  for i in py-motion py-vegetation py-swiss-alps py-audio; do skip $i "$i" "no Python with numpy here"; done
fi
item py-effects 300 "Effects: layer contract" -- "$python" Effects/checks.py

# 3. Validators (no Blender).
item validators 300 "Validators: scenes, timings, events, schema, credits, brands, personal data, files, plate" -- \
  "$python" Tools/validate.py --all --json "$work/validation.json"
wait

# 4. One tiny end-to-end render and pack on the CPU (192x128, 4 samples, plain test scene), including stop, resume, encode and import.
if [ $render = 0 ]; then
  skip e2e-render "Tiny end-to-end render, pack and import on the CPU" "left out with --no-render"
elif [ -z "$bpython" ]; then
  skip e2e-render "Tiny end-to-end render, pack and import on the CPU" "Blender 5.1.2 was not found"
elif ! command -v ffmpeg >/dev/null 2>&1 && [ "$(uname -s)" != Darwin ]; then
  skip e2e-render "Tiny end-to-end render, pack and import on the CPU" "ffmpeg was not found"
else
  imp="$("$swift" build --package-path "$root/MacApp" --show-bin-path 2>/dev/null || true)/p992-import"
  [ -x "$imp" ] && export P992_IMPORT="$imp"
  item e2e-render 3000 "Tiny end-to-end render, pack and import on the CPU" -- "$bpython" Tools/pack_selftest.py "$work/e2e" full
fi

P992_STARTED="$started" P992_SECONDS=$(( $(date +%s) - t0 )) P992_REHEARSAL=$rehearsal "$python" Tools/validate_report.py "$work" "$result" || {
  echo "The result file could not be written; the items are in $work/items.tsv" >&2; exit 4; }
echo
echo "Result: $result"
grep -q "$(printf '\tfail\t')" "$work/items.tsv" && exit 1
exit 0
