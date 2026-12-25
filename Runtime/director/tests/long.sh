#!/bin/bash
# One long run in the background, on a frozen copy of code and graphs, so that later edits do not disturb it.
#   Runtime/director/tests/long.sh NAME days=7 seed=160 place=miami [traffic=next]      result: $P992_RUNS/NAME.json (default /tmp/p992_runs), written every simulated hour; "finished": true at the end
# Four at once need about 37 minutes on 4 cores. Read with: python3 Runtime/director/tests/runs.py /tmp/p992_runs/NAME.json
set -euo pipefail; R=$(cd "$(dirname "$0")/../../.." && pwd); O=${P992_RUNS:-/tmp/p992_runs}; n=$1; shift; A=$O/app_$n; D=$O/data_$n
rm -rf "$A" "$D" "$O/$n.json"; mkdir -p "$A/director" "$D"; cp -r "$R"/Runtime/app/director/*.gd "$R"/Runtime/app/director/*.json "$R"/Runtime/app/director/paths "$A/director/"
printf '[application]\nconfig/name="longrun"\n' > "$A/project.godot"; cp "$R/Runtime/director/tests/longrun.gd" "$A/"; cp "$R"/cache/director/*.p9g "$R"/cache/director/*.json "$D/"
nohup nice -n 5 "${GODOT:-godot}" --headless --path "$A" --script "$A/longrun.gd" -- "out=$O/$n.json" "data=$D" "$@" > "$O/$n.log" 2>&1 &
echo "$n started, process $!, code $(md5sum < "$A/director/traffic_sim_next.gd" | cut -c1-8) (next) $(md5sum < "$A/director/traffic_sim.gd" | cut -c1-8) (default)"
