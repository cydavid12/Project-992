#!/bin/bash
# Copy this track into the app (Runtime/app/venue, generated, ignored by git) with its built assets from cache/venue.
#   Runtime/venue/install.sh [--build]     --build makes missing assets first (tunnels, stores, sounds)
set -euo pipefail; cd "$(dirname "$0")/../.."; R=$PWD; T=$R/Runtime/app/venue
if [ "${1:-}" = --build ]; then
  [ -f cache/audio/engine_idle.wav ] || python3 Audio/synth.py > /dev/null
  for s in tunnels stores sounds; do [ ! -f Runtime/venue/$s.py ] || python3 Runtime/venue/$s.py; done
fi
mkdir -p "$T"; printf '*\n' > "$T/.gitignore"
rsync -a --delete --exclude .gitignore --exclude '*.import' --exclude '*.uid' Runtime/venue/godot/ "$T/code_in/" 2>/dev/null || true
rsync -a Runtime/venue/godot/ "$T/"; rm -rf "$T/code_in"
[ ! -d cache/venue/app ] || rsync -a cache/venue/app/ "$T/assets/"
