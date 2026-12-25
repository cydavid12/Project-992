#!/bin/bash
# Runtime/nature/build.sh [species ...]  rebuild meshes and import them (textures: textures.py then tools/import_plants.gd -- tex)
cd "$(dirname "$0")"; python3 plants.py "$@" | tail -n ${LINES_OUT:-30}; python3 species.py; cd test; for s in "${@:-}"; do ${GODOT:-/opt/godot/Godot_v4.8-stable_linux.x86_64} --headless --path . --script res://nature/tools/import_plants.gd -- mesh "$s" 2>&1 | grep -E 'imported|ERROR'; done
