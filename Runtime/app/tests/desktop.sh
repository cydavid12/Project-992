#!/bin/bash
# Wallpaper logic against a scripted Mac, with its own settings folder. Usage: desktop.sh [displays]. About 35 seconds.
set -euo pipefail; cd "$(dirname "$0")/.."; T=$(mktemp -d); export XDG_DATA_HOME=$T P992_FAKE=$T/mac VK_ICD_FILENAMES=/usr/share/vulkan/icd.d/lvp_icd.json
timeout 80 xvfb-run -a -s "-screen 0 800x260x24" godot --path . --audio-driver Dummy --resolution 320x208 res://tests/desktop.tscn -- --fake-mac --standins --preset=balanced --fake-displays=${1:-1}
