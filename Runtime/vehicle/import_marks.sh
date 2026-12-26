#!/bin/bash
# Import settings for every picture and model of the vehicles: import_marks.sh ASSETS_DIR COMPRESS_MODE (0 as it is, 2 packed for the GPU)
set -euo pipefail; cd "$1"; mode=$2
find . -name '*.png' | sed 's|^\./||' | while read -r f; do      # with mip levels; normal maps marked as such; the lines of all kinds become the layers of one array
  if [ "$f" = traffic/lines.png ]; then set -- $(python3 -c "import json;print(*json.load(open('traffic/traffic.json'))['grid'])"); grep -qs "compress/mode=$mode" "$f.import" && grep -qs "slices/vertical=$2$" "$f.import" && continue
    printf '[remap]\n\nimporter="2d_array_texture"\ntype="CompressedTexture2DArray"\n\n[deps]\n\nsource_file="res://vehicle/assets/%s"\n\n[params]\n\ncompress/mode=%s\ncompress/high_quality=false\ncompress/channel_pack=0\nmipmaps/generate=true\nmipmaps/limit=-1\nslices/horizontal=%s\nslices/vertical=%s\n' "$f" "$mode" "$1" "$2" > "$f.import"; continue; fi
  grep -qs "compress/mode=$mode" "$f.import" && continue
  n=0; case $f in *_normal.png) n=1;; esac
  printf '[remap]\n\nimporter="texture"\ntype="CompressedTexture2D"\n\n[deps]\n\nsource_file="res://vehicle/assets/%s"\n\n[params]\n\ncompress/mode=%s\ncompress/high_quality=false\ncompress/normal_map=%s\nmipmaps/generate=true\ndetect_3d/compress_to=0\n' "$f" "$mode" $n > "$f.import"
done
find . -name '*.glb' | sed 's|^\./||' | while read -r f; do [ -f "$f.import" ] || printf '[remap]\n\nimporter="scene"\ntype="PackedScene"\n\n[deps]\n\nsource_file="res://vehicle/assets/%s"\n\n[params]\n\nmeshes/ensure_tangents=false\nmeshes/generate_lods=false\nmeshes/create_shadow_meshes=true\nmeshes/light_baking=0\nmeshes/force_disable_compression=true\nanimation/import=false\n' "$f" > "$f.import"; done
