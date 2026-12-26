#!/bin/bash
# Build the hand-finished fronts of a place and put them into worldgen's packed tiles. Usage: Runtime/facades/install.sh miami
# Needs: worldgen's build of the place (its tiles must already leave out the ids in replace_<slug>.json), and for the cafe furniture the scans named in OBJECTS.
set -euo pipefail; cd "$(dirname "$0")/../.."; slug=${1:-miami}
python3 Runtime/facades/build.py "$slug"
[ "$slug" != miami ] || python3 Runtime/facades/holiday.py cache 2>/dev/null | tail -1 || true      # where the season's lights hang on these fronts; without numba the old list stays
G=${GODOT:-}; [ -n "$G" ] || { [ -x Runtime/worldgen/godot/draw.sh ] && G=Runtime/worldgen/godot/draw.sh || G=godot; }      # must really draw: headless Godot re-saves the tiles with empty MultiMeshes
"$G" --headless --path Runtime/app --script "$PWD/Runtime/facades/godot/pack.gd" -- "$slug" 2>&1 | grep -E "^facades packed|ERROR|WARNING|error" | head -30
