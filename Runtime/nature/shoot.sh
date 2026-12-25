#!/bin/bash
# Runtime/nature/shoot.sh shots.json out_dir : one Godot run on the software rasteriser (needs xvfb and mesa-vulkan-drivers). Old pictures of the same shots are removed first.
cd "$(dirname "$0")/test"; mkdir -p "$2"; G=${GODOT:-/opt/godot/Godot_v4.8-stable_linux.x86_64}; L=$(mktemp)
for n in $(python3 -c "import json,sys;print(*[s['name'] for s in json.load(open(sys.argv[1]))['shots']])" "$1"); do rm -f "$2/$n.png"; done
[ -f .godot/global_script_class_cache.cfg ] || timeout 90 "$G" --headless --path . --import >/dev/null 2>&1
D=$((100 + RANDOM % 900 + $$ % 97)); timeout 200 xvfb-run -n $D -e /dev/stderr -s "-screen 0 1920x1200x24" timeout ${T:-110} stdbuf -oL "$G" --path . --rendering-method forward_plus --audio-driver Dummy -- "$1" "$2" > "$L" 2>&1 & P=$!
while kill -0 $P 2>/dev/null; do sleep 1; grep -qE "SCRIPT ERROR|SHADER ERROR" "$L" && { sleep 1; pkill -P $P; break; }; done; wait $P; R=$?
grep -vE '^(Godot|Vulkan|$)|XRANDR|^TextServer|xkbcomp|Errors from|keysym' "$L"; [ $R = 0 ] || echo "FAILED ($R) $1"; rm -f "$L"
