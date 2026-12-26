#!/bin/bash
# Wallpaper logic against a scripted Mac, then the first-start rules. One Godot at a time. Usage: desktop.sh [displays].
set -euo pipefail; cd "$(dirname "$0")/.."
T=$(mktemp -d); export XDG_DATA_HOME=$T P992_FAKE=$T/mac VK_ICD_FILENAMES=/usr/share/vulkan/icd.d/lvp_icd.json
../../Tools/draw --limit=580 --path . --audio-driver Dummy --resolution 320x208 --disable-vsync res://tests/desktop.tscn -- --fake-mac --standins --preset=balanced --fake-displays=${1:-1}
for t in first_start panel skyline; do timeout 60 godot --headless --path . --audio-driver Dummy -s tests/$t.gd | grep -E "FAIL|P992"; done; tests/make_app.sh
