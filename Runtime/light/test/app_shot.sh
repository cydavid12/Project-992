#!/bin/bash
# Scratch copy of Runtime/app with this light in it, without touching the app. app_shot.sh COPYDIR sync | app_shot.sh COPYDIR WxH out.png seconds [app options]
here="$(cd "$(dirname "$0")/.." && pwd)"; c=$1; shift
if [ "$1" = sync ]; then mkdir -p "$c"; cp -r "$here/../app/." "$c/"; rm -rf "$c/light" "$c"/.godot/imported/*.glsl-*; cp -r "$here/p992_light" "$c/light"
  echo 'class_name SkyRig extends "res://light/app_rig.gd"' > "$c/core/environment.gd"; cd "$c"; timeout 90 godot --headless --import 2>&1 | grep -iE "SCRIPT ERROR|glsl.*error|Parse" ; exit 0; fi
cd "$c"; L=$(mktemp); P992_LIGHT=${P992_LIGHT:-test} setsid timeout "$3" xvfb-run -a -s "-screen 0 $1x24" godot --rendering-driver vulkan --audio-driver Dummy --resolution "$1" -- --shot="$2" "${@:4}" >"$L" 2>&1 & P=$!
while kill -0 $P 2>/dev/null; do sleep .4; grep -q "SCRIPT ERROR" "$L" && { sleep .3; kill -- -$P 2>/dev/null; break; }; done
wait $P 2>/dev/null; [ $? = 124 ] && echo "TIMED OUT"; grep -vE "^$|Godot Engine|^Vulkan|   at: .*(core|servers|drivers)/|shader_cache" "$L" | head -14; rm -f "$L"; true
