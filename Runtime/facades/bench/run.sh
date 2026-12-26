#!/bin/bash
# Build, pack and draw the bench street.   Runtime/facades/bench/run.sh <out prefix> <km:HH[:look]> ...    OLD=1: the kit before fin/collins; KEEP=1: only draw
set -euo pipefail; cd "$(dirname "$0")/../../.."; R=$PWD; U="$HOME/.local/share/Project 992/worlds/bench"
if [ -z "${KEEP:-}" ]; then
  [ -d Runtime/app/light ] || Runtime/app/tools/plug_in.sh >/dev/null || true; rm -rf "$U/facades" cache/facades/bench; nice -n 5 python3 Runtime/facades/bench/street.py ${OLD:+--old} | tail -1      # about 8 s of processor
  # no tiles and no MultiMeshes here, so packing without a renderer loses nothing
  mkdir -p "$U/shared"; cat > cache/bench_tex.gd <<'G'
extends SceneTree
func _init() -> void:
	for n in ["noise_a", "plaster_a", "plaster_n", "grime_a"]: var i := Image.load_from_file("user://worlds/bench/png/%s.png" % n); i.generate_mipmaps(n == "plaster_n"); ResourceSaver.save(ImageTexture.create_from_image(i), "user://worlds/bench/shared/%s.res" % n)
	quit()
G
  godot --headless --path Runtime/app -s "$R/cache/bench_tex.gd" 2>&1 | grep -E "ERROR|error" | head -5 || true
  godot --headless --path Runtime/app -s "$R/Runtime/facades/godot/pack.gd" -- bench 2>&1 | grep -E "^facades packed|ERROR|error" | sort | uniq -c | head -20
fi
Tools/draw --path Runtime/app --resolution "${SIZE:-1280x720}" -s "$R/Runtime/facades/bench/street.gd" -- "$@" 2>&1 | grep -E "triangles|ERROR|error|gdshader" | sort | uniq -c | head -30
