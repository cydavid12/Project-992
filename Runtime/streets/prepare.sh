#!/bin/bash
# Everything from nothing: scans, masks, signs, furniture, GPU arrays. Usage: prepare.sh [bptc|raw] [road size] [sets]; bptc is the shipped quality, raw only for quick tests (8 times the memory). Then copy or link godot/streets into Runtime/app/streets.
set -e; cd "$(dirname "$0")"; C=$(cd ../.. && pwd)/cache/streets; G=godot/streets/gen; mkdir -p $C/pack $C/fonts $G/furniture
[ -f $C/pack/decal_04_ah.png ] && [ -f $C/pack/pave_00_ah.mip ] || python3 -I fetch.py
if [ ! -f $C/fonts/Overpass-800.ttf ]; then (cd $C/fonts; u=$(curl -s https://registry.npmjs.org/@fontsource/overpass/latest | python3 -c "import json,sys;print(json.load(sys.stdin)['dist']['tarball'])"); curl -sL "$u" | tar xz package
 python3 -c "
from fontTools.ttLib import TTFont
for w in (600,700,800): t=TTFont(f'package/files/overpass-latin-{w}-normal.woff2'); t.flavor=None; t.save(f'Overpass-{w}.ttf')"); fi
python3 masks.py; python3 signs.py; python3 furniture.py | sed -n 1p; cp signs.json furniture.json $G/; cp $C/furniture/*.glb $G/furniture/; touch $G/.gdignore; rm -f $G/.gdignore
Q=${1:-bptc}; N=${2:-2048}; W=${3:-road,pave,macro,decal}; P=()   # three bakes side by side: about 80 s in bptc on 4 cores
bake() { ${GODOT:-gdr} --path godot -s streets/bake.gd -- $C/pack $Q $1 $2 $3 2>&1 | grep -iE "error|^[a-z]+(ah|nra)" || true; }
[[ $W == *road* ]] && { bake $N road only & }
[[ $W == *pave* ]] && { bake $((N / 2)) pave only & }
[[ $W == *decal* ]] && { bake $((N / 2)) macro,decal masks & }
wait
