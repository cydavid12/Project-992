#!/bin/bash
# Everything from nothing: scans, masks, signs, furniture, GPU arrays. Usage: prepare.sh [raw|bptc] [road size]. Then copy or link godot/streets into Runtime/app/streets.
set -e; cd "$(dirname "$0")"; C=$(cd ../.. && pwd)/cache/streets; G=godot/streets/gen; mkdir -p $C/pack $C/fonts $G/furniture
[ -f $C/pack/decal_04_ah.png ] || python3 -I fetch.py
if [ ! -f $C/fonts/Overpass-800.ttf ]; then (cd $C/fonts; u=$(curl -s https://registry.npmjs.org/@fontsource/overpass/latest | python3 -c "import json,sys;print(json.load(sys.stdin)['dist']['tarball'])"); curl -sL "$u" | tar xz package
 python3 -c "
from fontTools.ttLib import TTFont
for w in (600,700,800): t=TTFont(f'package/files/overpass-latin-{w}-normal.woff2'); t.flavor=None; t.save(f'Overpass-{w}.ttf')"); fi
python3 masks.py; python3 signs.py; python3 furniture.py | sed -n 1p; cp signs.json furniture.json $G/; cp $C/furniture/*.glb $G/furniture/; touch $G/.gdignore; rm -f $G/.gdignore
${GODOT:-gdr} --path godot -s streets/bake.gd -- $C/pack ${1:-raw} ${2:-2048} ${3:-road,pave,macro,decal} 2>&1 | grep -iE "error|^[a-z]" || true
