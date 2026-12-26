#!/bin/bash
# A small project of far city and light rig for sky_sheet.gd: sky_yard.sh DIR [other p992_light]. Then: Tools/draw --path DIR -s res://sky_sheet.gd -- out=... shots=...
here="$(cd "$(dirname "$0")" && pwd)"; y=$1; mkdir -p "$y"; s="$here/../../skyline"
cp "$s"/{project.godot,skyline.gd,facade.gdshader,pack.bin,meta.json} "$here/sky_sheet.gd" "$y/"; rm -rf "$y/light"; cp -r "${2:-$here/../p992_light}" "$y/light"
cd "$y" && rm -f .godot/imported/*.glsl-* && timeout 120 godot --headless --import 2>&1 | grep -E "ERROR" -A1 | sort -u | head
