#!/bin/bash
# One command: tools, index, download and build of the reviewed library into cache/scans.  Usage: Runtime/scans/get.sh [PLACE|all] [JOBS]   e.g. get.sh miami 3
# Finished assets are skipped, so it can be stopped and started again. About 30 s per object and job slot.
set -euo pipefail; cd "$(dirname "$0")"; P=${1:-all}; N=${2:-3}; PY=/opt/scanpy/bin/python; ROOT=$(cd ../..; pwd)
[ -x $PY ] || python3 -m venv /opt/scanpy
bash setup.sh "$ROOT/cache/scans/node"
[ -s "$ROOT/cache/scans/index/obja.jsonl" ] && [ -s "$ROOT/cache/scans/index/ambientcg.json" ] || $PY find.py index
r=0; $PY build.py make -j "$N" $($PY catalog.py ids object "$P") || r=1
$PY surfaces.py make -j "$N" $($PY catalog.py ids surface "$P") || r=1
find "$ROOT/cache/scans/out" "$ROOT/cache/scans/surfaces" \( -name "*.glb" -not -name leaf_src.glb -o -name "*.ktx2" \) -print0 | xargs -0 $PY ktxflag.py  # repairs files built before 25 December 05:00 UTC
exit $r
