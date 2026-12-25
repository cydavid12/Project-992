#!/bin/bash
# Bench for parking houses, no built city needed: tools/garage_street.sh <folder> [name x z height look_x look_z look_y fov hour lod] ...   (z: south is +, fronts at z = -10)
set -euo pipefail
here=$(cd "$(dirname "$0")/.." && pwd); R=$here/../..; out=$(mkdir -p "$1" && cd "$1" && pwd); shift
python3 "$here/tools/garage_street.py" "$out" > "$out/tris.txt"
python3 -c "import sys; sys.path.insert(0, sys.argv[1]); import wg_textures as T; T.OUT = sys.argv[2]; T.noise()" "$here" "$out"
{ echo 'config_version=5'; sed -n '/^\[rendering\]/,$p' "$R/Runtime/app/project.godot" | grep -v '^p992_plain'; } > "$out/project.godot"
"$R/Tools/draw" --path "$out" --script "$here/tools/garage_street.gd" -- "$out" "$here/godot/shaders" "$@" 2>&1 | grep -E "shot |ERROR|error|at line|^ *[0-9]+ \|" | head -40
