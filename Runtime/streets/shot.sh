#!/bin/bash
# Capture with the software rasteriser: shot.sh out.png key=value ... (see godot/bench.gd). Errors only.
o=$(realpath -m "$1"); shift; R=$(cd "$(dirname "$0")/../.." && pwd)
timeout ${T:-90} gdr --quit-after 90 --path "$R/Runtime/streets/godot" -s bench.gd -- glb=${GLB:-$R/cache/streets/demo/miami.glb} sky=$R/cache/streets/hdri/${SKY:-kloofendal_overcast_puresky}.hdr out="$o" "$@" 2>&1 | grep -iE "error|E  |warn" | head -${N:-12}
