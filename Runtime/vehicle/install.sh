#!/bin/bash
# Puts the vehicles into the Godot project (Runtime/app/vehicle, generated: never into git) and imports them. Run after export/make.py.
# --fast: textures stay uncompressed (quick, for tests here); the default compresses them for the GPU, which the app that ships needs.
set -euo pipefail
mode=2; [ "${1:-}" = --fast ] && mode=0
cd "$(dirname "$0")/../.."; A=Runtime/app/vehicle; C=cache/runtime/vehicle
[ -f $C/car_L0.glb ] || { echo "run python3 Runtime/vehicle/export/make.py first" >&2; exit 1; }
mkdir -p $A/assets; rsync -a --exclude '*.uid' Runtime/vehicle/godot/ $A/; rsync -a --exclude '*.import' $C/ $A/assets/
cd $A/assets
for f in *.png; do                       # textures: GPU-compressed with mip levels; normal maps marked as such
  grep -qs "compress/mode=$mode" "$f.import" && continue
  n=0; case $f in *_normal.png) n=1;; esac
  printf '[remap]\n\nimporter="texture"\ntype="CompressedTexture2D"\n\n[deps]\n\nsource_file="res://vehicle/assets/%s"\n\n[params]\n\ncompress/mode=%s\ncompress/high_quality=true\ncompress/normal_map=%s\nmipmaps/generate=true\ndetect_3d/compress_to=0\n' "$f" $mode $n > "$f.import"
done
for f in *.glb; do [ -f "$f.import" ] || printf '[remap]\n\nimporter="scene"\ntype="PackedScene"\n\n[deps]\n\nsource_file="res://vehicle/assets/%s"\n\n[params]\n\nmeshes/ensure_tangents=false\nmeshes/generate_lods=false\nmeshes/create_shadow_meshes=true\nmeshes/light_baking=0\nmeshes/force_disable_compression=true\nskins/use_named_skins=true\nanimation/import=false\n' "$f" > "$f.import"; done
cd ../..; timeout "${IMPORT_TIMEOUT:-900}" godot --headless --path . --import 2>&1 | grep -E 'ERROR|SCRIPT|Parse' || true
