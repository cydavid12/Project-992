#!/bin/bash
# Runtime/nature/shoot.sh shots.json out_dir : one Godot run on the software rasteriser (needs xvfb and mesa-vulkan-drivers). Old pictures of the same shots are removed first.
cd "$(dirname "$0")/test"; mkdir -p "$2"; G=${GODOT:-/opt/godot/Godot_v4.8-stable_linux.x86_64}; L=$(mktemp)
for n in $(python3 -c "import json,sys;print(*[s['name'] for s in json.load(open(sys.argv[1]))['shots']])" "$1"); do rm -f "$2/$n.png"; done
D=$((100 + RANDOM % 900 + $$ % 97)); timeout 200 xvfb-run -n $D -e /dev/stderr -s "-screen 0 1920x1200x24" timeout ${T:-110} "$G" --path . --rendering-method forward_plus --audio-driver Dummy -- "$1" "$2" > "$L" 2>&1; R=$?
grep -vE '^(Godot|Vulkan|$)|XRANDR|^TextServer|xkbcomp|Errors from|keysym' "$L"; [ $R = 0 ] || echo "FAILED ($R) $1"; rm -f "$L"
