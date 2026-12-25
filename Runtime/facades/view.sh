#!/bin/bash
# Pictures of one front in the packed world (software rasteriser here). Usage: Runtime/facades/view.sh miami <id-prefix> <out prefix> [time]; SHOTS="drive night" picks views
set -euo pipefail; cd "$(dirname "$0")/../.."; R=$PWD; mkdir -p cache/facades/shots
python3 Runtime/facades/shots.py "$1" "$2" ${4:-} > cache/facades/shots/shots.json
export VK_ICD_FILENAMES=${VK_ICD_FILENAMES:-/usr/share/vulkan/icd.d/lvp_icd.json} P992_LIGHT=${P992_LIGHT-test}
xvfb-run -a -s "-screen 0 ${SIZE:-1280x832}x24" godot --path Runtime/app --audio-driver Dummy --resolution "${SIZE:-1280x832}" --script "$R/Runtime/facades/godot/shot.gd" -- "${WORLD:-$HOME/.local/share/Project 992/worlds/$1}" "$3" "$R/cache/facades/shots/shots.json" 2>&1 | grep -E "triangles|ERROR|error" | cut -c1-300 | head -20
