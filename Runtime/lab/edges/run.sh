#!/bin/bash
# Edge crawl of thin things, measured on a test causeway. run.sh OUT "name:key=value,...;name:..." [frames=60 speed=20]   (keys: edges.gd)   then: python3 edges.py OUT name name ...
# Plants join when cache/edges/bench/nature_assets holds a copy of cache/nature/built.
# Needs cache/streets/furniture (Runtime/streets: signs.py, furniture.py). Software renderer: the picture counts, its time does not.
set -e; here="$(cd "$(dirname "$0")" && pwd)"; R=$(cd "$here/../../.." && pwd); P=$R/cache/edges/bench; out=$1; runs=$2; shift 2; mkdir -p "$P/streets" "$P/furniture" "$out"
cp "$here"/{project.godot,edges.gd,bench_paint.gdshader} "$P/"; cp "$R"/Runtime/streets/godot/streets/{thin.gd,thin.gdshaderinc,furniture.gdshader,surface.gdshaderinc} "$P/streets/"; cp "$R"/cache/streets/furniture/*.glb "$P/furniture/"; touch "$P/furniture/.gdignore"; mkdir -p "$P/nature"; cp -r "$R"/Runtime/nature/godot/{scripts,shaders} "$P/nature/"
timeout 200 godot --headless --path "$P" --import 2>&1 | grep -iE "error" | head || true
"$R/Tools/draw" --path "$P" --fixed-fps 30 --disable-vsync --resolution 960x540 -s edges.gd -- out="$(realpath "$out")" "runs=$runs" "$@" 2>&1 | grep -E "P992|ERROR|error|   at: .*res:" | head -30
