#!/bin/bash
# Copy this track into the app (Runtime/app/venue, generated, ignored by git) with its built assets from cache/venue.
#   Runtime/venue/install.sh [--build]     --build makes missing assets first (tunnels, stores, sounds)
set -euo pipefail; cd "$(dirname "$0")/../.."; R=$PWD; T=$R/Runtime/app/venue
# The sound library is made again whenever its recipe changed, also without --build when sounds are already installed (about a minute on a free 4-core machine).
want=$(cat Audio/*.py Audio/recipe.json Runtime/venue/sounds.py Runtime/venue/pack/pack_sounds.gd | (sha256sum 2>/dev/null || shasum -a 256) | cut -c1-16); stale=
[ "$(cat cache/audio/.stamp 2>/dev/null)" = "$want" ] || { [ "${1:-}" != --build ] && [ ! -d "$T/assets/sounds" ]; } || { echo "venue: making the sounds"; python3 Audio/synth.py > /dev/null && echo "$want" > cache/audio/.stamp || echo "venue: the sounds could not be made (python3 with numpy and scipy?)"; }
[ "$(cat "$T/assets/sounds/.stamp" 2>/dev/null)" = "$want" ] || { [ -d "$T/assets/sounds" ] && stale=1; } || true
if [ "${1:-}" = --build ]; then
  for s in tunnels stores landmarks sounds; do [ ! -f Runtime/venue/$s.py ] || python3 Runtime/venue/$s.py; done
fi
mkdir -p "$T"; printf '*\n' > "$T/.gitignore"
rsync -a --delete --exclude .gitignore --exclude '*.import' --exclude '*.uid' Runtime/venue/godot/ "$T/code_in/" 2>/dev/null || true
rsync -a Runtime/venue/godot/ "$T/"; rm -rf "$T/code_in"
# Packed assets stay in the app folder; make what is missing (needs Godot).
G="${GODOT:-godot} --headless --path Runtime/app"; B=$R/cache/venue/build
if [ -n "$stale" ] && [ "${1:-}" != --build ]; then python3 Runtime/venue/sounds.py > /dev/null && timeout 600 $G -s "$R/Runtime/venue/pack/pack_sounds.gd" -- "$B" 2>&1 | grep -E "^packed|SCRIPT ERROR" || true; fi
if [ "${1:-}" = --build ]; then
  timeout 300 $G --import > /dev/null 2>&1 || true
  for s in tunnels stores landmarks sounds; do timeout 600 $G -s "$R/Runtime/venue/pack/pack_$s.gd" -- "$B" 2>&1 | grep -E "^packed|SCRIPT ERROR|SHADER ERROR" || true; done
fi
if [ -f "$T/assets/sounds/list.json" ] && { [ -n "$stale" ] || [ "${1:-}" = --build ]; }; then echo "$want" > "$T/assets/sounds/.stamp"; fi
for s in tunnels stores landmarks sounds; do [ -d "$T/assets/$s" ] || echo "venue: $s not built yet, run Runtime/venue/install.sh --build"; done
