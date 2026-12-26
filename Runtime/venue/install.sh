#!/bin/bash
# Copy this track into the app (Runtime/app/venue, generated, ignored by git) with its built assets from cache/venue.
#   Runtime/venue/install.sh [--build]     --build makes missing assets first (tunnels, stores, sounds)
set -euo pipefail; cd "$(dirname "$0")/../.."; R=$PWD; T=$R/Runtime/app/venue
if [ "${1:-}" = --build ]; then
  [ -f cache/audio/engine_idle.wav ] || python3 Audio/synth.py > /dev/null
  for s in tunnels stores landmarks sounds; do [ ! -f Runtime/venue/$s.py ] || python3 Runtime/venue/$s.py; done
  for b in Runtime/venue/*/build.py; do python3 "$b"; done      # known buildings of one place, added to the catalogue of landmarks
fi
mkdir -p "$T"; printf '*\n' > "$T/.gitignore"
rsync -a --delete --exclude .gitignore --exclude '*.import' --exclude '*.uid' Runtime/venue/godot/ "$T/code_in/" 2>/dev/null || true
rsync -a Runtime/venue/godot/ "$T/"; rm -rf "$T/code_in"
# Packed assets stay in the app folder; make what is missing (needs Godot).
G="${GODOT:-godot} --headless --path Runtime/app"; B=$R/cache/venue/build
if [ "${1:-}" = --build ]; then
  timeout 300 $G --import > /dev/null 2>&1 || true
  for s in tunnels stores landmarks sounds; do timeout 600 $G -s "$R/Runtime/venue/pack/pack_$s.gd" -- "$B" 2>&1 | grep -E "^packed|SCRIPT ERROR|SHADER ERROR" || true; done
fi
for s in tunnels stores landmarks sounds; do [ -d "$T/assets/$s" ] || echo "venue: $s not built yet, run Runtime/venue/install.sh --build"; done
