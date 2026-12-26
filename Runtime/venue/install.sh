#!/bin/bash
# Copy this track into the app (Runtime/app/venue, generated, ignored by git) with its built assets from cache/venue.
#   Runtime/venue/install.sh [--build [part ...]]     --build makes the assets first: tunnels stores landmarks sounds, or only the named ones
# Needs godot (or GODOT=<path>) and python3 with numpy and scipy (tunnels also opencv, and the free pictures of Tools/fetch_polyhaven.py). Works with the bash 3.2 of macOS.
# The sound library alone: Runtime/venue/install.sh --build sounds
set -euo pipefail; cd "$(dirname "$0")/../.."; R=$PWD; T=$R/Runtime/app/venue; build=
if [ "${1:-}" = --build ]; then shift; build=${*:-tunnels stores landmarks sounds}; fi
PY=${PYTHON:-python3}; mkdir -p "$T" "$R/cache/venue/build" "$R/cache/audio" "$R/cache/log"; printf '*\n' > "$T/.gitignore"; bad=0
command -v rsync >/dev/null || { echo "venue: rsync is missing"; exit 1; }
# macOS has no `timeout`: without this the packing was skipped there without a word
limit() { if command -v timeout >/dev/null; then timeout "$@"; else perl -e 'alarm shift; exec @ARGV or die' "$@"; fi; }
wants() { case " $build " in *" $1 "*) return 0;; esac; return 1; }

rsync -a Runtime/venue/godot/ "$T/"

# ---- the sound library: made again whenever its recipe changed, also without --build when sounds are already installed (45 s on a free 4-core machine)
want=$(cat Audio/*.py Audio/recipe.json Runtime/venue/sounds.py Runtime/venue/pack/pack_sounds.gd | (sha256sum 2>/dev/null || shasum -a 256) | cut -c1-16)
if ! wants sounds && [ -d "$T/assets/sounds" ] && [ "$(cat "$T/assets/sounds/.stamp" 2>/dev/null)" != "$want" ]; then build="$build sounds"; fi
if wants sounds && [ "$(cat cache/audio/.stamp 2>/dev/null)" != "$want" ]; then
  echo "venue: making the sounds"
  if "$PY" Audio/synth.py > cache/log/sounds.log 2>&1; then echo "$want" > cache/audio/.stamp; else echo "venue: FAILED, the sounds could not be made (python3 with numpy and scipy?): $(tail -1 cache/log/sounds.log)"; bad=1; fi
fi
for s in $build; do
  [ -f "Runtime/venue/$s.py" ] || { echo "venue: there is no part $s"; exit 1; }
  "$PY" "Runtime/venue/$s.py" > "cache/log/venue_$s.log" 2>&1 || { echo "venue: FAILED $s.py: $(tail -1 "cache/log/venue_$s.log")"; bad=1; build=$(printf " %s " "$build" | sed "s/ $s / /"); }      # nothing half made is packed
  if [ "$s" = landmarks ]; then for b in Runtime/venue/*/build.py; do "$PY" "$b" >> cache/log/venue_landmarks.log 2>&1 || { echo "venue: FAILED $b: $(tail -1 cache/log/venue_landmarks.log)"; bad=1; }; done; fi      # known buildings of one place, added to the catalogue
done

# ---- pack what was made (needs Godot); the packed files stay in the app's folder
if [ -n "$build" ]; then
  G=${GODOT:-$(command -v godot || true)}; [ -n "$G" ] || { echo "venue: FAILED, Godot was not found (GODOT=<path>)"; exit 1; }
  [ -d Runtime/app/.godot ] || limit 600 "$G" --headless --path Runtime/app --import > cache/log/venue_import.log 2>&1 || true
  for s in $build; do
    limit 600 "$G" --headless --path Runtime/app -s "$R/Runtime/venue/pack/pack_$s.gd" -- "$R/cache/venue/build" > "cache/log/venue_pack_$s.log" 2>&1 || true
    grep -E "^packed|SCRIPT ERROR|SHADER ERROR" "cache/log/venue_pack_$s.log" || { echo "venue: FAILED packing $s: $(tail -1 "cache/log/venue_pack_$s.log")"; bad=1; }
  done
  if wants sounds && [ -f "$T/assets/sounds/list.json" ] && [ "$(cat cache/audio/.stamp 2>/dev/null)" = "$want" ]; then echo "$want" > "$T/assets/sounds/.stamp"; fi
fi
for s in tunnels stores landmarks sounds; do [ -n "$(ls "$T/assets/$s" 2>/dev/null)" ] || echo "venue: $s not built yet, run Runtime/venue/install.sh --build $s"; done
exit $bad
