#!/bin/bash
# Puts the vehicles into the Godot project (Runtime/app/vehicle: generated, ignores itself in git) and imports them. Builds what is missing or out of date first.
#   Runtime/vehicle/install.sh [--fast] [--no-build]
# --fast: textures stay uncompressed (quick, for tests here); the default compresses them for the GPU, which the app that ships needs.
set -euo pipefail
cd "$(dirname "$0")/../.."; A=Runtime/app/vehicle; C=cache/runtime/vehicle; mode=2; build=1
for a in "$@"; do case $a in --fast) mode=0;; --no-build) build=0;; *) echo "unknown option $a" >&2; exit 1;; esac; done
if [ $build = 1 ]; then python3 Runtime/vehicle/export/make.py final; python3 Runtime/vehicle/export/vehicles.py; fi
[ -f $C/car_L0.glb ] || { echo "nothing exported yet: run without --no-build" >&2; exit 1; }
mkdir -p $A/assets; echo '*' > $A/.gitignore
cp -r Runtime/vehicle/godot/. $A/; cp -ru $C/. $A/assets/
rm -f $A/assets/traffic/stamp.json $A/assets/traffic/*_lines.png*; bash Runtime/vehicle/import_marks.sh $A/assets $mode
cd Runtime/app; timeout "${IMPORT_TIMEOUT:-1200}" godot --headless --path . --import 2>&1 | grep -E 'ERROR|SCRIPT|Parse' || true
