#!/bin/bash
# Put every track's Godot folder and built data into this project (copies, ignored by git), then import. Safe to run again after any change.
#   tools/plug_in.sh [--status]     --status only says what is there and which command builds what is missing
set -euo pipefail; cd "$(dirname "$0")/.."; R=$(cd ../.. && pwd); missing=0
have() { if [ -e "$2" ]; then printf '%-12s ready\n' "$1"; else printf '%-12s MISSING   %s\n' "$1" "$3"; missing=$((missing+1)); return 1; fi; }
copy() { [ "${ONLY:-}" = status ] || { mkdir -p "$2"; rsync -a --delete "${@:3}" "$1/" "$2/"; }; }
[ "${1:-}" = --status ] && ONLY=status
command -v rsync >/dev/null || apt-get install -y -qq rsync >/dev/null
[ "${ONLY:-}" = status ] || { mkdir -p director/paths; rsync -a --delete "$R/Runtime/director/paths/" director/paths/; }     # only rt/director's files count
have light "$R/Runtime/light/p992_light/light_rig.gd" "merge rt/light" && copy "$R/Runtime/light/p992_light" light --exclude "*.uid" || true
have skyline "$R/Runtime/skyline/pack.bin" "python3 Runtime/skyline/model.py" && copy "$R/Runtime/skyline" skyline --include skyline.gd --include facade.gdshader --include pack.bin --include meta.json --exclude "*" || true
have director "$(ls "$R"/cache/director/*.p9g 2>/dev/null | head -1)" "Runtime/director/build_all.sh miami" && copy "$R/cache/director" director/graphs --include "*-core.p9g" --include "*.p9g" --include "*.ambient.json" --include "*.path.json" --exclude "*" || true
have streets "$R/Runtime/streets/godot/streets/gen/road_ah.res" "GODOT=<script that starts Godot on lavapipe> Runtime/streets/prepare.sh bptc 2048" && copy "$R/Runtime/streets/godot/streets" streets --exclude '*.uid' || true
have neon "$R/Runtime/facades/godot/neon/neon_city.gd" "merge rt/facades" && copy "$R/Runtime/facades/godot/neon" neon --exclude "*.uid" --exclude "bench*" || true      # light of the signs on the ground
have nature "$R/cache/nature/built" "see Build once in Runtime/nature/API.md" && { copy "$R/Runtime/nature/godot" nature --exclude '*.uid'; copy "$R/cache/nature/built" nature_assets; } || true
have car "$R/cache/runtime/vehicle/car_L0.glb" "python3 Runtime/vehicle/export/make.py final (Blender)" && { [ "${ONLY:-}" = status ] || (cd "$R" && Runtime/vehicle/install.sh ${CAR_MODE:-${P992_AS_BUILT:+--no-build}}); } || true
have venue "$R/cache/venue" "Runtime/venue/install.sh --build" && { [ "${ONLY:-}" = status ] || (cd "$R" && Runtime/venue/install.sh); } || true
# P992_AS_BUILT=1: take the finished cars and people as they lie there, build nothing (tools/make_app_mac.sh)
if [ -n "${P992_AS_BUILT:-}" ] && [ -d cast/assets ]; then have cast "$PWD/cast/assets" "" && rsync -a --exclude .gitignore --exclude assets "$R/Runtime/cast/godot/" cast/
else have cast "$R/cache/runtime/cast/raw" "Runtime/cast/install.sh miami (Blender, 15 min)" && { [ "${ONLY:-}" = status ] || (cd "$R" && Runtime/cast/install.sh $(ls cache/worlds)); } || true; fi
have world "$(ls -d "$R"/cache/worlds/*/world.json 2>/dev/null | head -1)" "Runtime/worldgen/build.sh miami first" || true
# The world folder's own road graph wins in the app and goes stale when the director changes: the current full graph takes its place.
[ "${ONLY:-}" = status ] || for w in "$R"/cache/worlds/*/; do g="$R/cache/director/$(basename "$w")"; rm -f "$w/director.p9g" "$w/director.ambient.json" "$w"/director*.path.json; [ -f "$g.p9g" ] || continue
  cp "$g.p9g" "$w/director.p9g"; cp "$g.ambient.json" "$w/director.ambient.json" 2>/dev/null || true
  for x in "" .winter; do [ ! -f "$g$x.path.json" ] || cp "$g$x.path.json" "$w/director$x.path.json"; done; done     # the set drive was made for exactly this graph
[ "${ONLY:-}" = status ] || timeout 300 godot --headless --path . --import 2>&1 | grep -E -A2 'SCRIPT ERROR|SHADER ERROR|Parse Error|Failed' | head -40 || true
# where along the drive the special moments have room: goes stale with every new path
[ "${ONLY:-}" = status ] || ! [ -f cast/events.gd ] || ! [ -f director/graphs/miami.p9g ] || timeout 300 godot --headless --path . -s tests/events_play.gd -- --scan-if-stale="$PWD/cast/spots/miami.json" 2>&1 | grep 'places of the events' || echo "places of the events NOT checked"
echo "$missing parts missing"
