#!/bin/bash
# Wallpaper logic against a scripted Mac, then the first-start rules. One Godot at a time. Usage: desktop.sh [displays].
set -euo pipefail; cd "$(dirname "$0")/.."
python3 tools/pack_check.py selftest
T=$(mktemp -d); export XDG_DATA_HOME=$T P992_FAKE=$T/mac VK_ICD_FILENAMES=/usr/share/vulkan/icd.d/lvp_icd.json
timeout 100 xvfb-run -a -s "-screen 0 800x260x24" godot --path . --audio-driver Dummy --resolution 320x208 res://tests/desktop.tscn -- --fake-mac --standins --preset=balanced --fake-displays=${1:-1}
timeout 60 godot --headless --path . --audio-driver Dummy -s tests/first_start.gd
