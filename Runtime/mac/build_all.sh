#!/bin/bash
# The whole build on the Mac in one go, in the right order:  caffeinate -d -s Runtime/mac/build_all.sh [--from=N]
# Logs: cache/log/mac_N_name.log. Every finished step leaves cache/log/mac_N.ok with the commit; run again after a fault, it goes on where it stopped (the same commit), --from=N does N and all after it again.
# Last line: BUILD READY, or STOP with step, reason and log. Works with the bash 3.2 of macOS. PY: the Python with numpy, scipy, numba ... (cache/venv is used when it is there).
set -uo pipefail; cd "$(dirname "$0")/../.." || exit 1; R=$PWD; L=cache/log; mkdir -p "$L"; from=99
for a in "$@"; do case $a in --from=*) from=${a#*=};; *) echo "STOP unknown option $a"; exit 1;; esac; done
[ -d cache/venv/bin ] && export PATH="$R/cache/venv/bin:$PATH"; export P992_MATS=1; head=$(git rev-parse HEAD)
free=$(df -k . | awk 'NR == 2 {print int($4 / 1048576)}'); [ "$free" -ge 30 ] || { echo "STOP only $free GB free, 30 are needed"; exit 1; }
n=0
step() { n=$((n + 1)); local name=$1; shift; local log=$L/mac_${n}_$name.log ok=$L/mac_$n.ok t=$SECONDS
  if [ "$n" -lt "$from" ] && [ "$(cat "$ok" 2>/dev/null)" = "$head" ]; then echo "$n $name: done before"; return; fi
  rm -f "$ok"; echo "$(date +%H:%M) $n $name ..."; if "$@" > "$log" 2>&1; then echo "$head" > "$ok"; echo "   $(( (SECONDS - t) / 60 )) min"; else echo "STOP step $n $name: $(tail -1 "$log" | cut -c1-200)  ($log)"; exit 1; fi; }
G=${GODOT:-godot}
vehicles() { python3 Runtime/vehicle/export/pack.py cache/rtvehicle/final cache/runtime/vehicle && Runtime/vehicle/install.sh; }
city() { rm -f cache/worldgen/miami/plants.json; NORAYS=1 Runtime/worldgen/build.sh miami all && [ -s cache/worlds/miami/world.json ] && [ cache/worlds/miami/world.json -nt "$L/mac_start" ]; }
people() { Runtime/cast/install.sh miami; [ cache/worlds/miami/cast.p9ca -nt "$L/mac_start" ]; }      # without this file nobody walks and no car is parked
drips() { "$G" --headless --path Runtime/app -s tools/drips.gd -- user://worlds/miami; }
plug() { Runtime/app/tools/plug_in.sh; "$G" --headless --path Runtime/app --import; Runtime/app/tools/plug_in.sh --status | tail -1 | grep -q '^0 parts missing'; }
tests() { python3 Runtime/director/fresh.py miami && cmp cache/director/miami.p9g cache/worlds/miami/director.p9g && Runtime/app/tests/all_scripts.sh && "$G" --headless --path Runtime/app -s tests/run.gd && "$G" --headless --path Runtime/app -s tests/steady.gd && "$G" --headless --path Runtime/app -s tests/first_start.gd; }
[ -f "$L/mac_start" ] && [ "$(cat "$L/mac_start")" = "$head" ] || echo "$head" > "$L/mac_start"
step streets  Runtime/streets/prepare.sh bptc 2048
step plants   Runtime/nature/build_all.sh
step vehicles vehicles
step city     city
step people   people
step drips    drips
step venue    Runtime/venue/install.sh --build
step plug     plug
step tests    tests
echo "BUILD READY $(git log -1 --format=%h), $((SECONDS / 60)) minutes"
