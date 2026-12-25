#!/bin/bash
# Runs a test script on the software rasteriser. Usage: run.sh seconds script.gd args...   Stops at once when a script does not load.
t=$1; shift; s=$1; shift
cd "$(dirname "$0")"
# Godot does not notice a changed .glslinc: drop the compiled shaders when one is newer.
if [ -n "$(find -L light -name '*.gls*' -newer .godot/p992_glsl -o -name '*.gd' -newer .godot/p992_gd 2>/dev/null)" ] || [ ! -e .godot/p992_gd ]; then
  (flock 9; if [ -n "$(find -L light -name '*.gls*' -newer .godot/p992_glsl -o -name '*.gd' -newer .godot/p992_gd 2>/dev/null)" ] || [ ! -e .godot/p992_gd ]; then [ -n "$(find -L light -name '*.gls*' -newer .godot/p992_glsl 2>/dev/null)" ] && rm -f .godot/imported/*.glsl-*; timeout 60 godot --headless --import 2>&1 | grep -iE 'error|fail'; touch .godot/p992_glsl .godot/p992_gd; fi) 9>/tmp/p992_glsl.lock
fi
F='^$|Godot Engine|^Vulkan|   at: .*(core|servers|drivers)/'
c=$(timeout 20 godot --headless --check-only -s "$s" 2>&1 | grep -E "Parse Error|Compile Error|Failed to load|reload \(" ); [ -n "$c" ] && { echo "$c"; exit 1; }
L=$(mktemp); setsid timeout "$t" xvfb-run -a godot --rendering-driver vulkan --audio-driver Dummy --disable-vsync -s "$s" -- "$@" >"$L" 2>&1 & P=$!
while kill -0 $P 2>/dev/null; do sleep .4; grep -q "SCRIPT ERROR" "$L" && { sleep .3; kill -- -$P 2>/dev/null; echo "STOPPED on a script error"; break; }; done
wait $P 2>/dev/null; [ $? = 124 ] && echo "TIMED OUT after $t s"
grep -vE "$F" "$L"; rm -f "$L"; true
