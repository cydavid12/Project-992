#!/bin/bash
# Build a district from nothing (or only what is missing) and install it where the app looks (user://worlds).
#   Runtime/worldgen/build.sh miami [first|all]      first = Ocean Drive, Collins and 5th Street (about 4 minutes); all = the whole district
# Needs Godot 4.8 (Runtime/app/tools/setup_linux.sh) and: numba embreex (only for wg_seen.py) numpy scipy shapely pyproj rasterio osmium pyarrow lxml mapbox_earcut pillow, osmium-tool. Only to measure again in the laser scan (Runtime/data/lidar): laspy[lazrs]==2.7.0 matplotlib.
# Also apt: osmium-tool (without it the first import works, but slower).
set -euo pipefail
cd "$(dirname "$0")/../.."; R=$PWD; slug=${1:-miami}; part=${2:-first}; W=$R/Runtime/worldgen
python3 -c "import numpy, scipy, shapely, pyproj, rasterio, osmium, pyarrow, lxml, mapbox_earcut, PIL" || { echo "python3 -m pip install numpy scipy shapely pyproj rasterio osmium pyarrow lxml mapbox_earcut pillow"; exit 1; }
geo=$(python3 -c "import json,sys;print(json.load(open(sys.argv[1]))['geo_slug'])" "$W/districts/$slug.json")
python3 "$W/wg_inputs.py" "$slug" --geo || python3 "$W/wg_import.py" "$slug"      # also when they were prepared from an older district file
[ ! "cache/geo/$geo/place.npz" -nt "cache/worldgen/$slug/plants.json" ] || rm -f "cache/worldgen/$slug/plants.json"      # plants of the old ground
# trees measured in the laser scan (Runtime/nature/trees_lidar.py; NOAA and USGS, public domain), kept with the district because reading the scan again takes 3 GB
[ ! -f "$W/districts/trees_$slug.json.gz" ] || [ -f "cache/nature/trees/$slug.json" ] || { mkdir -p cache/nature/trees; python3 -c "import gzip,sys;open(sys.argv[2],'wb').write(gzip.open(sys.argv[1]).read())" "$W/districts/trees_$slug.json.gz" "cache/nature/trees/$slug.json"; }
[ -f cache/stores/font/Oswald.ttf ] || python3 World/stores_tex.py
mats=(); [ -z "${P992_MATS:-}" ] || mats=(--mats); [ -f cache/worldgen/shared/tex/signs_a.png ] || { python3 "$W/wg_textures.py"; mats=(--mats); }
if [ -f "Runtime/places/$slug/materials.json" ] && [ "Runtime/places/$slug/materials.json" -nt "cache/worldgen/$slug/tex/signs_a.png" ]; then python3 "$W/wg_textures.py" "$slug"; mats=(--mats); fi
# surfaces of the houses (scans of Poly Haven and our own water marks, half a minute)
if [ ! -f cache/worldgen/shared/tex/runs_g.png ] || [ "$W/wg_textures.py" -nt cache/worldgen/shared/tex/runs_g.png ]; then python3 "$W/wg_textures.py" --walls; mats=(--mats); fi
# leaks, rust and peeled paint as separate pictures on the walls, off by default (own simulation, needs numba; half a minute)
if [ "${P992_GRIME:-0}" = 1 ] && [ Runtime/worldgen/grime_tex.py -nt cache/worldgen/shared/tex/grime_decals_a.png ]; then python3 "$W/grime_tex.py" cache/worldgen/shared/tex && mats=(--mats) || echo "note: no leaks and rust on the walls (python3 -m pip install numba)"; fi
# photographs of twelve shop rooms (Blender, about 10 minutes on 4 cores, once)
if [ ! -f cache/worldgen/shared/tex/shops_a.png ]; then [ -f cache/worldgen/shared/shops/hotel.npy ] || Tools/bl heavy "$W/bake_shops.py" -- > cache/worldgen/shared/shops.log 2>&1; python3 "$W/bake_shops.py"; mats=(--mats); fi
# rt/streets may have got new scans since its textures were baked: a missing one does not fail, it shows as brown concrete on every road and bridge
if [ -f Runtime/streets/godot/streets/gen/road_ah.res ] && ! python3 - <<'P'
import glob, json, os, sys
n = sum(k.startswith("road/") for k in json.load(open("Runtime/streets/sources.json"))); f = glob.glob("cache/streets/pack/road_??_ah.png")
sys.exit(len(f) < n or max(map(os.path.getmtime, f)) > os.path.getmtime("Runtime/streets/godot/streets/gen/road_ah.res"))
P
then
  (cd Runtime/streets && python3 -I fetch.py | tail -1 && GODOT="$W/godot/draw.sh" ./prepare.sh bptc 2048) || echo "note: the scans of rt/streets could not be renewed"; mats=(--mats)
fi
[ -f Runtime/streets/godot/streets/gen/road_ah.res ] || echo "note: rt/streets is not built (Runtime/streets/prepare.sh bptc 2048): plain roads, no street furniture"
[ -f cache/nature/built/species.json ] || echo "note: rt/nature is not built (Runtime/nature/build_all.sh): no plants will show, and palms keep no measured sizes"
# one line and an end, instead of half a city with exit code 0. ALLOW_MISSING=1 builds without streets, plants or thinning
python3 "$W/wg_inputs.py" "$slug" || [ -n "${ALLOW_MISSING:-}" ] || exit 1
only=(); reg=()
if [ "$part" = first ]; then r=$(python3 -c "import json,sys;print(json.load(open(sys.argv[1]))['first_tiles'])" "$W/districts/$slug.json"); only=("--only=$r"); reg=("$r"); fi
# plants by rt/nature, then what the camera can see, then only that is built. The committed visibility list is used as it is; SEEN=1 measures it again (about 15 minutes; after a change of path, roads or houses)
own=$(python3 -c "import sys;sys.path.insert(0,sys.argv[1]);from wg_buildings import own;print(int(hasattr(own(sys.argv[2]),'plants')))" "$W" "$slug")
if [ "$own" = 0 ]; then
  if [ -n "${SEEN:-}" ] || [ ! -f "$W/seen_$slug.json" ]; then python3 "$W/wg_seen.py" "$slug"; fi
  new=; if [ -n "${SEEN:-}" ] || ! python3 "$W/wg_nature.py" "$slug" fresh; then python3 "$W/wg_nature.py" "$slug" place; new=1; fi
  if [ -n "$new" ] || [ ! -f "cache/worldgen/$slug/seen_plants.npz" ]; then python3 "$W/wg_seen.py" "$slug" --plants || [ -n "${ALLOW_MISSING:-}" ] || { echo "STOP: the plants could not be tested for visibility"; exit 1; }; fi
  python3 "$W/wg_nature.py" "$slug" write
fi
# known buildings as models of their own: made first, because the tiles leave out only houses whose model exists
[ ! -f "Runtime/venue/$slug/build.py" ] || { grep -qs city_landmark cache/venue/build/landmarks/catalogue.json && [ cache/venue/build/landmarks/catalogue.json -nt "Runtime/venue/$slug/build.py" ]; } || python3 "Runtime/venue/$slug/build.py" || echo "note: the landmarks of $slug could not be built; ordinary houses stay there"
# elevated railways: no column in a lane, 5 m of air over every road, a guideway below every train. When roads or path have moved the layout is made again; when that does not help either, there is neither guideway nor train
if [ -f "$W/districts/rail_$slug.json" ] && ! python3 "$W/wg_rail.py" "$slug" check; then
  echo "the guideways do not fit this city any more: laid out again"; python3 "$W/wg_rail.py" "$slug" layout || { python3 "$W/wg_rail.py" "$slug" off; echo "NOTE: no elevated railway and no trains in this build"; }
fi
python3 "$W/wg_tiles.py" "$slug" ${only[@]+"${only[@]}"}
# the road graph belongs to the network.json written just now: built again when it was made from another one, or from none
if [ -f "Runtime/director/paths/$slug.json" ] && ! python3 - "$slug" <<'P'
import hashlib, json, struct, sys
try:
    b = open("cache/director/%s.p9g" % sys.argv[1], "rb").read(); have = json.loads(b[12:12 + struct.unpack("<I", b[8:12])[0]]).get("network", {}).get("md5")
except OSError: have = None
sys.exit(have != hashlib.md5(open("cache/worldgen/%s/network.json" % sys.argv[1], "rb").read()).hexdigest())
P
then Runtime/director/build_all.sh "$slug" || echo "note: no road graph for this city (Runtime/director/build_all.sh $slug)"; fi
case "$(uname)" in Darwin) U="$HOME/Library/Application Support/Project 992";; *) U="${XDG_DATA_HOME:-$HOME/.local/share}/Project 992";; esac
mkdir -p "$U" cache/worlds; [ -e "$U/worlds" ] || ln -s "$R/cache/worlds" "$U/worlds"
# always: classes added by other tracks are unknown until the project has been scanned again
bash Runtime/app/tools/plug_in.sh || true
# The pack needs a real renderer: with --headless Godot silently drops the positions of all instances.
run=("${GODOT:-godot}"); [ "$(uname)" = Darwin ] || { export VK_ICD_FILENAMES=${VK_ICD_FILENAMES:-/usr/share/vulkan/icd.d/lvp_icd.json}; run=(xvfb-run -a "${run[@]}" --audio-driver Dummy); }
pack() { "${run[@]}" --path Runtime/app --script "$W/godot/pack.gd" -- "$slug" "$R/cache/worldgen" user://worlds "$@" 2>&1 | grep -E "^packed|SCRIPT ERROR|SHADER ERROR|no material" || { echo "pack failed"; exit 1; }; }
fronts() { GODOT="$W/godot/draw.sh" bash Runtime/facades/install.sh "$slug" || [ $? = 141 ] || exit 1; }      # 141: it only shows 30 lines of Godot's messages and closes the pipe; the work is done by then
# nothing on the Porsche's path, no trunk or post in a lane, no branch under 2.6 m: offenders are turned, moved or dropped before the pack
clear_() { [ ! -f "Runtime/director/paths/$slug.json" ] || python3 "$W/wg_clear.py" "$slug" || { echo "STOP: something stands on the path of the Porsche: cache/worldgen/$slug/clear.json"; exit 1; }; }
clear_
python3 "$W/wg_names.py" "$slug"      # real street names on masts and stop signs
pack ${reg[@]+"${reg[@]}"} ${mats[@]+"${mats[@]}"}

if [ -f "Runtime/facades/replace_$slug.json" ]; then      # hand-finished fronts. Installing them can change the list of houses they replace: then those tiles are built once more
  old=$(mktemp); cp "Runtime/facades/replace_$slug.json" "$old"
  fronts
  python3 - "$slug" "$old" > "$old.tiles" <<'P'
import json, sys
def ids(f): j = json.load(open(f)); return set(j["skip"]) | set(j.get("keep", [])) | {k + "#" + c for k, v in j.get("paint", {}).items() for c in ["".join(v)]}
a, b = (ids(f) for f in (sys.argv[2], "Runtime/facades/replace_%s.json" % sys.argv[1]))
d = {k.split("#")[0] if len(k.split("#")) > 2 else k for k in a ^ b}      # also when only the colours changed: the upper volumes wear them
t = [q["tile"] for q in json.load(open("cache/worldgen/%s/buildings.json" % sys.argv[1]))["buildings"] if q["id"] in d or q["id"].split("#")[0] in d]
if t: print(",".join(str(f(q[k] for q in t)) for f in (min, max) for k in (0, 1)))
P
  r=$(cat "$old.tiles"); if [ -n "$r" ]; then python3 "$W/wg_tiles.py" "$slug" "--only=$r"; clear_; python3 "$W/wg_names.py" "$slug"; pack "$r"; fronts; fi
fi
[ ! -f "Runtime/venue/$slug/place.json" ] || python3 Runtime/venue/set_down.py "$slug" || echo "note: landmarks not set down"
# files of an earlier build that the world no longer names
python3 - "cache/worlds/$slug" <<'P'
import json, os, sys
k = {l["file"] for t in json.load(open(sys.argv[1] + "/world.json"))["tiles"] for l in t["lods"]}; old = [f for f in os.listdir(sys.argv[1]) if f.startswith("tile_") and f not in k]; [os.remove(os.path.join(sys.argv[1], f)) for f in old]; print(len(old), "old tile files removed")
P
bash Runtime/app/tools/plug_in.sh || true      # puts the road graph beside the new world
if grep -q '"ocean_side"' "$W/districts/$slug.json"; then python3 Runtime/ocean/bed_from_world.py "$slug" "cache/worlds/$slug"; fi      # depth map for the sea
python3 "$W/wg_check.py" "$slug" ${only[@]+"${only[@]}"} || echo "the check found faults: cache/worldgen/$slug/validation.json"
# every wall within 60 m of the drive must reach the drawn ground along its whole foot
[ "$part" = first ] || [ ! -f "Runtime/director/paths/$slug.json" ] || python3 "$W/wg_feet.py" "$slug" --json "cache/worldgen/$slug/feet.json" || echo "walls end above the ground: cache/worldgen/$slug/feet.json"
# the finished city in the picture: rays from the camera along the lap, at the levels really shown (5 to 8 minutes; NORAYS=1 leaves it out)
[ -n "${NORAYS:-}" ] || [ "$part" = first ] || [ ! -f "Runtime/director/paths/$slug.json" ] || { python3 "$W/wg_rays.py" "$slug" --json "cache/worldgen/$slug/rays.json" | tail -42 || echo "houses in the air, holes or open walls: cache/worldgen/$slug/rays.json"; python3 "$W/wg_rays.py" "$slug" --stand --json "cache/worldgen/$slug/stand.json" | head -50 || true; }
[ ! -f "Runtime/director/paths/$slug.json" ] || python3 "$W/wg_solids.py" "$slug"      # what stops a car, for the traffic and the accidents
[ ! -f "Runtime/director/paths/$slug.json" ] || python3 "$W/wg_clear.py" "$slug" --check || { echo "STOP: something stands on the path of the Porsche: cache/worldgen/$slug/clear.json"; exit 1; }
