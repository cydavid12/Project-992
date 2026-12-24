#!/usr/bin/env bash
# One-time preparation of the scanned plants (about 1.9 GB downloaded, 257 MB kept in cache/vegetation). Repeatable: finished species are skipped.
#   World/vegetation_setup.sh [PYTHON]    PYTHON needs numpy, scipy and pillow
set -euo pipefail
cd "$(dirname "$0")/.."; PY="${1:-python3}"; S=World/vegetation_scans.py; mark=cache/vegetation/.done; mkdir -p "$mark"
for a in fir_tree_01 pine_tree_01 fir_sapling_medium island_tree_01; do
  [ -e "$mark/$a" ] && continue
  echo "Preparing $a"
  "$PY" $S fetch $a; "$PY" $S split $a; "$PY" $S tex $a; Tools/bl light $S -- $a; "$PY" $S clean $a; : > "$mark/$a"
done
for a in grass_medium_01 fern_02 moss_01 shrub_01 shrub_02; do
  [ -e "$mark/$a" ] && continue
  echo "Preparing $a"
  for c in fetch tex parts; do "$PY" $S $c $a; done; : > "$mark/$a"
done
echo "Scanned plants ready"
