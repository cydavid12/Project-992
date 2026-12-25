#!/bin/bash
# Puts the vehicles into the Godot project (Runtime/app/vehicle: generated, ignores itself in git) and imports them. Builds what is missing or out of date first.
#   Runtime/vehicle/install.sh [--fast] [--no-build]
# --fast: textures stay uncompressed (quick, for tests here); the default compresses them for the GPU, which the app that ships needs.
set -euo pipefail
cd "$(dirname "$0")/../.."; A=Runtime/app/vehicle; C=cache/runtime/vehicle; mode=2; build=1
for a in "$@"; do case $a in --fast) mode=0;; --no-build) build=0;; *) echo "unknown option $a" >&2; exit 1;; esac; done
if [ $build = 1 ]; then python3 Runtime/vehicle/export/make.py final; python3 Runtime/vehicle/export/vehicles.py; python3 Runtime/vehicle/export/fleet.py; fi
[ -f $C/car_L0.glb ] || { echo "nothing exported yet: run without --no-build" >&2; exit 1; }
mkdir -p $A/assets; echo '*' > $A/.gitignore
cp -r Runtime/vehicle/godot/. $A/; cp -ru $C/. $A/assets/
cd $A/assets; rm -f traffic/stamp.json traffic/fleet_stamp.json
find . -name '*.png' | sed 's|^\./||' | while read -r f; do      # with mip levels; normal maps marked as such
  grep -qs "compress/mode=$mode" "$f.import" && continue
  n=0; case $f in *_normal.png) n=1;; esac
  printf '[remap]\n\nimporter="texture"\ntype="CompressedTexture2D"\n\n[deps]\n\nsource_file="res://vehicle/assets/%s"\n\n[params]\n\ncompress/mode=%s\ncompress/high_quality=false\ncompress/normal_map=%s\nmipmaps/generate=true\ndetect_3d/compress_to=0\n' "$f" $mode $n > "$f.import"
done
find . -name '*.glb' | sed 's|^\./||' | while read -r f; do [ -f "$f.import" ] || printf '[remap]\n\nimporter="scene"\ntype="PackedScene"\n\n[deps]\n\nsource_file="res://vehicle/assets/%s"\n\n[params]\n\nmeshes/ensure_tangents=false\nmeshes/generate_lods=false\nmeshes/create_shadow_meshes=true\nmeshes/light_baking=0\nmeshes/force_disable_compression=true\nanimation/import=false\n' "$f" > "$f.import"; done
cd ../..; timeout "${IMPORT_TIMEOUT:-1200}" godot --headless --path . --import 2>&1 | grep -E 'ERROR|SCRIPT|Parse' || true
