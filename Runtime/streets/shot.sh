#!/bin/bash
# Capture with the software rasteriser: shot.sh out.png key=value ... (see godot/bench.gd). Errors only.
o=$(realpath -m "$1"); shift; R=$(cd "$(dirname "$0")/../.." && pwd)
# gdr lives in the repo root. This host cannot install it on the system PATH.
export PATH="$(cd "$(dirname "$0")/../.." && pwd):${PATH}"
# lavapipe at 1920 takes minutes; T is both the wall clock and Godot's quit timer.
# Collect the log first: head would close the pipe and kill Godot before the png is written.
log=$(mktemp)
timeout ${T:-90} gdr --quit-after ${T:-90} --path "$R/Runtime/streets/godot" -s bench.gd -- glb=${GLB:-$R/cache/streets/demo/miami.glb} sky=$R/cache/streets/hdri/${SKY:-kloofendal_overcast_puresky}.hdr out="$o" "$@" >"$log" 2>&1
st=$?
grep -iE "error|E  |warn" "$log" | head -${N:-12} || true
rm -f "$log"
exit $st
