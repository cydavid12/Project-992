#!/bin/bash
# People, creatures, heroes, incidents, boats, trains, aircraft and special moments -> Runtime/app/cast (generated, ignores itself in git).
#   Runtime/cast/install.sh [place ...]      builds what is missing or older than its sources; places: where people walk (needs Runtime/worldgen/build.sh <place> with fronts and plants first: they are laid round everything that was built)
# First run about 15 minutes on 4 cores, 1.5 GB in cache/runtime/cast. Needs Blender 5.1.2 (Tools/setup-worker.sh), Godot 4.8, numpy scipy numba shapely mapbox_earcut pillow meshoptimizer, curl, and Runtime/vehicle/install.sh for the cars.
set -euo pipefail; cd "$(dirname "$0")/../.."; R=$PWD; X=Runtime/cast/export; C=cache/runtime/cast; A=Runtime/app/cast; mkdir -p $C/{raw,cap,craft} cache/log $A/assets; echo '*' > $A/.gitignore; export R X C
command -v rsync >/dev/null || apt-get install -y -qq rsync >/dev/null
new() { for f in "${@:2}"; do [ "$1" -nt "$f" ] || return 0; done; return 1; }; export -f new           # true if $1 is missing or older than a source
# People and dogs: fetched once (2.9 GB pass through, 0.4 GB stay), dressed and set in motion here
rm -f $C/raw/people_{summer,autumn,winter}.p9ca $A/assets/people_{summer,autumn,winter}.res
if new $C/raw/people_folk.p9ca $X/folk{,_acts,_dog,_move,_skin,_read,_face}.py $X/acts.py $X/folk_files.txt; then
  python3 $X/folk_fetch.py > cache/log/folk_fetch.log 2>&1 && P992_JOBS=${P992_JOBS:-4} python3 $X/folk.py > cache/log/folk.log 2>&1 && python3 $X/folk_check.py || echo "FAILED people: cache/log/folk_fetch.log, cache/log/folk.log (run this again: it goes on where it stopped)"; fi
if [ ! -f $C/craft/craft_water.py ]; then git fetch -q origin lib/craft; for f in core rail water; do git show FETCH_HEAD:World/craft_$f.py > $C/craft/craft_$f.py; done; fi      # trains and boats: finished parts of lib/craft
one() { n=$1; z=$C/cap/$n.npz; r=$C/raw/$n.p9ca
  if [ ! -f $z ] || { [ ! -s $z ] && new $r $z $X/actor.py; }; then Tools/bl light $X/capture.py -- "$n" "$R/$z" > cache/log/cap_$n.log 2>&1 || { echo "FAILED $n: cache/log/cap_$n.log"; return 0; }; fi
  ! new $r $z $X/actor.py || python3 $X/actor.py $z $r || return 0
  [ ! -s $z ] || { touch -r $z $z.t; : > $z; touch -r $z.t $z; rm $z.t; }; }; export -f one      # the recording (up to 2.5 GB each, 7 GB in all) is not needed any more; its empty file keeps the date
python3 -c "import sys; sys.path.insert(0, '$X'); import actors; print('\n'.join(actors.ACTORS))" | xargs -P 3 -I{} bash -c 'one {}'
for p in "$@"; do python3 $X/places.py "$p"; done
rsync -a --exclude .gitignore --exclude assets Runtime/cast/godot/ $A/; todo=()
for r in $C/raw/*.p9ca; do n=$(basename $r .p9ca); [ $A/assets/$n.res -nt $r ] && { [ $n != people_folk ] || [ $A/assets/$n.res -nt Runtime/cast/godot/bake.gd ]; } || todo+=("$n"); done
cd Runtime/app; godot --headless --path . --import > /dev/null 2>&1 || true
[ ${#todo[@]} = 0 ] || godot --headless --path . --script res://cast/bake.gd -- "$R/$C/raw" "${todo[@]}" 2>&1 | grep -E "^baked|ERROR" || true
echo "cast installed: $(ls cast/assets | wc -l) assets, $(du -sm cast/assets | cut -f1) MB"
