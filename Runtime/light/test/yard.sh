#!/bin/bash
# Reference street. yard.sh YARD STREETS_WORKTREE sync | yard.sh YARD SECONDS out=... key=value
here="$(cd "$(dirname "$0")" && pwd)"; y=$1; shift
if [ "$2" = sync ]; then s=$1; mkdir -p "$y"; cp -r "$s/Runtime/streets/godot/." "$y/"; cp "$here/project.godot" "$here/yard.gd" "$y/"; rm -rf "$y/light"; cp -r "$here/../../app/light" "$y/light"; cp "$s"/cache/streets/demo/miami* "$y/"
  rm -rf "$y"/.godot/imported/*.glsl-*; cd "$y"; timeout 100 godot --headless --import 2>&1 | grep -iE "Parse Error|glsl.*error" | sort -u | head; exit 0; fi
cd "$y"; t=$1; shift; c=$(timeout 20 godot --headless --check-only -s yard.gd 2>&1 | grep -A1 "Parse Error"); [ -n "$c" ] && { echo "$c"; exit 1; }
L=$(mktemp); setsid timeout "$t" xvfb-run -a godot --rendering-driver vulkan --audio-driver Dummy --disable-vsync -s yard.gd -- "$@" >"$L" 2>&1 & P=$!
while kill -0 $P 2>/dev/null; do sleep .4; grep -q "SCRIPT ERROR" "$L" && { sleep .3; kill -- -$P 2>/dev/null; break; }; done
wait $P 2>/dev/null; [ $? = 124 ] && echo "TIMED OUT"; grep -vE '^$|Godot Engine|^Vulkan|   at: .*(core|servers|drivers)/|shader_cache|ObjectDB' "$L" | head -12; rm -f "$L"; true
