#!/bin/bash
# Runs a test script on the software rasteriser. Usage: run.sh seconds script.gd args...   Stops at once when a script does not load.
t=$1; shift; s=$1; shift
cd "$(dirname "$0")"
F='^$|Godot Engine|^Vulkan|   at: .*(core|servers|drivers)/'
c=$(timeout 20 godot --headless --check-only -s "$s" 2>&1 | grep -E "Parse Error|Compile Error|Failed to load|reload \(" ); [ -n "$c" ] && { echo "$c"; exit 1; }
timeout "$t" xvfb-run -a godot --rendering-driver vulkan --audio-driver Dummy --disable-vsync -s "$s" -- "$@" 2>&1 | grep -vE "$F"
[ "${PIPESTATUS[0]}" = 124 ] && echo "TIMED OUT after $t s"; true
