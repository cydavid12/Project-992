#!/bin/bash
# Packs and draws what slice.py built: slice.sh <out prefix> "k18.2 k18.2r" [time] [WxH]      NOPACK=1: only draw again. NOMATS=1: keep the materials of the last pack. KEEP_TEX=1: new shaders, old textures
set -euo pipefail; cd "$(dirname "$0")/../../.."; R=$PWD; O=$R/cache/${SLICE:-slice}; export XDG_DATA_HOME=$O/xdg; mkdir -p "$XDG_DATA_HOME"
out=$1; shots=${2:-k18.2}; t=${3:-2026-03-21T10:30}; size=${4:-1280x720}
if [ -z "${NOPACK:-}" ]; then
  m=--mats; [ -z "${NOMATS:-}" ] || m=; export P992_KEEP_TEX=${KEEP_TEX:-}
  Tools/draw --limit=2400 --path Runtime/app --script "$R/Runtime/worldgen/godot/pack.gd" -- miami "$O" "$O/world" $m 2>&1 | grep -E "^packed|ERROR|no material|rror" | cut -c1-300 | sort | uniq -c | head -30
fi
python3 - "$O" "$shots" "$t" "${FRAMES:-6}" "${WET:-0}" <<'P'
import json, sys
o, s, t, f, w = sys.argv[1:]
c = json.load(open(o + "/cams.json"))
json.dump([dict(name=n, time=t, frames=int(f), **({"weather": {"cloud": .9, "rain": .6}} if w != "0" else {}), **c[n]) for n in s.split()], open(o + "/shots.json", "w"))
P
P992_LIGHT=${P992_LIGHT-test} Tools/draw --limit=2400 --path Runtime/app --resolution "$size" --script "$R/Runtime/facades/godot/shot.gd" -- "$O/world/miami" "$out" "$O/shots.json" 2>&1 | grep -E "triangles|ERROR|rror" | cut -c1-300 | head -20
