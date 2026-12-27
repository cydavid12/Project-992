#!/bin/bash
# Runtime/nature/build_all.sh [--check]   everything in cache/nature/built from an empty cache, in the one order that works. Finished steps are skipped; a step runs again when its scripts changed.
# The order matters: plants.py needs twigs/twigs.json; species.py needs that, tex/bark_scale.json, tex/ground.json and mesh/tris.json; impostors need the imported meshes and textures.
# Needs godot 4.8 and python3 with numpy scipy opencv-python-headless shapely trimesh fast-simplification; impostors need a display (Linux without one: Xvfb and a Vulkan driver are used). NATURE_RAW=1: uncompressed textures, only for software rendering.
set -euo pipefail; H=$(cd "$(dirname "$0")" && pwd); R=$(cd "$H/../.." && pwd); C="$R/cache/nature"; G=${GODOT:-$(command -v godot || echo /opt/godot/Godot_v4.8-stable_linux.x86_64)}; S="$C/steps"; cd "$H"
[ "${1:-}" = --check ] && exec python3 species.py check
python3 -c 'import numpy, scipy, cv2, shapely, trimesh, fast_simplification' || { echo "pip install numpy scipy opencv-python-headless shapely trimesh fast-simplification"; exit 1; }
"$G" --version >/dev/null || { echo "Godot 4.8 not found: set GODOT"; exit 1; }; mkdir -p "$S" "$C/built"
sum() { cat "$@" | python3 -c 'import hashlib, sys; print(hashlib.sha256(sys.stdin.buffer.read()).hexdigest())'; }
step() {    # name, "scripts it depends on", command: the stamp holds the scripts' hash and is written only after success
  local n=$1 h t=$SECONDS; h=$(sum $2)${3:-}; if [ "$(cat "$S/$n" 2>/dev/null)" = "$h" ]; then echo "$n: done before"; return; fi
  echo "$n ..."; "do_$n" || { echo "FAILED: $n"; exit 1; }; echo "$h" > "$S/$n"; echo "$n: $((SECONDS - t)) s"; }
engine() { local L; L=$(mktemp); (cd test && "$G" --headless --path . --script res://nature/tools/import_plants.gd -- "$@") > "$L" 2>&1 || true; grep -E 'imported|ERROR' "$L" | head -5; grep -q 'imported [1-9]' "$L" && ! grep -q 'SCRIPT ERROR' "$L"; local r=$?; rm -f "$L"; return $r; }
do_sources() { python3 fetch.py | tail -2; }
do_twigs() { python3 twigs.py | tail -1; }
do_textures() { python3 textures.py twigs bark ground small; }
do_plants() { python3 plants.py | tail -1; }
do_species() { python3 species.py; }
do_import_mesh() { engine mesh; }
do_import_tex() { for p in bark_ twig_ litter_; do engine tex $p || return 1; done; engine ground; }
do_bake() {       # one Godot run per kind, so a stopped run goes on where it was
  local X="" s L d T=(); L=$(mktemp); [ "$(uname)" != Darwin ] || T=(--always-on-top)   # macOS stops drawing a covered window: the bake would wait for ever
  [ -f test/.godot/global_script_class_cache.cfg ] || (cd test && "$G" --headless --path . --import >/dev/null 2>&1) || true
  if [ "$(uname)" = Linux ] && [ -z "${DISPLAY:-}" ]; then d=$((300 + $$ % 600)); Xvfb :$d -screen 0 1280x800x24 >/dev/null 2>&1 & X=$!; sleep 1; export DISPLAY=:$d; fi
  for s in $(python3 species.py imp); do
    K=$(python3 species.py key $s); [ "$(cat "$S/bake_$s" 2>/dev/null)" = "$K" ] && continue
    # an empty stamp is of the time before 26 December. Its picture is still right if everything was finished with the scripts of that day, and only the palms and Miami's own broad leaves have changed since
    [ -f "$S/bake_$s" ] && [ ! -s "$S/bake_$s" ] && [ "$(cat "$S/bake" 2>/dev/null)" = $OLD ] && [[ ! $s =~ ^(palm.*|seagrape|liveoak|maquis|bougainvillea|heath)$ ]] && { echo "$K" > "$S/bake_$s"; continue; }
    (cd test && "$G" --path . ${T[@]+"${T[@]}"} --audio-driver Dummy res://bake.tscn -- "$s") > "$L" 2>&1 & local P=$! i=0; while kill -0 $P 2>/dev/null && [ $i -lt "${NATURE_BAKE_LIMIT:-600}" ] && ! grep -q 'SCRIPT ERROR' "$L"; do sleep 1; i=$((i + 1)); done
    if kill -0 $P 2>/dev/null || ! grep -q "$s 3" "$L"; then pkill -P $P 2>/dev/null; kill $P 2>/dev/null; grep -m3 ERROR "$L"; [ -n "$X" ] && kill $X; return 1; fi; echo "$K" > "$S/bake_$s"; echo "$s" >> "$S/fresh"; done
  [ -n "$X" ] && kill $X; rm -f "$L"; }
do_impostors() {  # only the kinds baked since the last time, when the others are there
  local s only=; [ -f "$S/impostors" ] && [ -s "$S/fresh" ] && only=$(sort -u "$S/fresh" | paste -sd,); if [ -n "$only" ]; then python3 species.py far ${only//,/ }; else python3 textures.py imp; fi && python3 species.py || return 1
  if [ -n "$only" ]; then for s in ${only//,/ }; do engine tex "imp_$s" || return 1; done; else engine tex imp_ || return 1; fi; rm -f "$S/fresh"; }
OLD=26d4adbb23b5a991920b41e5cc3b4ed3c5bdd9ee9552fb880ded33153960473c
RAW=${NATURE_RAW:-}; V="../../World/vegetation_plants.py ../../World/vegetation_mesh.py"
step sources fetch.py
step twigs "fetch.py twigs.py"
step textures "twigs.py textures.py"
step plants "plants.py twigs.py $V"
step species "plants.py twigs.py textures.py species.py $V"
step import_mesh "plants.py twigs.py godot/tools/import_plants.gd $V"
step import_tex "twigs.py textures.py godot/tools/import_plants.gd" "$RAW"
step bake "plants.py twigs.py textures.py species.py test/bake.gd godot/shaders/leaf_body.gdshaderinc godot/shaders/bark_body.gdshaderinc $V"
step impostors "plants.py twigs.py textures.py species.py test/bake.gd godot/shaders/leaf_body.gdshaderinc godot/shaders/bark_body.gdshaderinc godot/tools/import_plants.gd $V" "$RAW"
do_species >/dev/null; python3 species.py check
