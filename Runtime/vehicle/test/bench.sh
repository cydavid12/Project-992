#!/bin/bash
# A small project of its own with the traffic only (no Porsche, no city), for pictures and counts: bench.sh make DIR [--bptc] | bench.sh shot DIR WxH options of street.gd ...
# The sky photograph is not in the repository: any .hdr through test/road_sky.py, given with --hdri=.
set -euo pipefail; R=$(cd "$(dirname "$0")/../../.." && pwd); what=$1; D=$2; shift 2
if [ "$what" = make ]; then
  mkdir -p "$D/vehicle/assets/traffic"; cp -r "$R/Runtime/vehicle/godot/." "$D/vehicle/"; cp "$R/Runtime/vehicle/test/street.gd" "$D/"; cp -u "$R"/cache/runtime/vehicle/traffic/*.{glb,json,png} "$D/vehicle/assets/traffic/"; rm -f "$D"/vehicle/assets/traffic/*_lines.png "$D"/vehicle/{car,view,count}.tscn "$D"/vehicle/{car,view,count,check}.gd
  sed -e '/^config\/icon/d;/^run\/main_scene/d;/^\[shader_globals\]/,/^\[debug\]/d;/^settings\/profiler/d;/borderless/d;/custom_user/d' "$R/Runtime/app/project.godot" > "$D/project.godot"
  printf '[gd_scene load_steps=2 format=3]\n\n[ext_resource type="Script" path="res://street.gd" id="1"]\n\n[node name="S" type="Node3D"]\nscript = ExtResource("1")\n' > "$D/street.tscn"
  A=$D/vehicle bash "$R/Runtime/vehicle/import_marks.sh" "$D/vehicle/assets" "$([ "${1:-}" = --bptc ] && echo 2 || echo 0)"
  cd "$D"; timeout 900 godot --headless --path . --import 2>&1 | grep -E 'ERROR|SCRIPT|Parse' || true
else
  size=$1; shift; cd "$D"; "$R/Tools/draw" --rendering-driver vulkan --path . --resolution "$size" res://street.tscn -- "$@" 2>&1 | grep -vE '^$|Godot Engine|^Vulkan|shader_cache|   at: .*(core|servers|drivers)/' | head -${LINES_MAX:-12}
fi
