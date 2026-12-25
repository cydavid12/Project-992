#!/bin/bash
# Run the project on Linux without a GPU (Xvfb + Mesa lavapipe). Usage: play.sh [WxH] -- <app options>, or play.sh --headless -- ...
set -euo pipefail
cd "$(dirname "$0")/.."; size=2560x1440; pre=()
while [ $# -gt 0 ] && [ "$1" != "--" ]; do case "$1" in --headless) pre+=(--headless);; [0-9]*x[0-9]*) size=$1;; *) pre+=("$1");; esac; shift; done   # e.g. --fixed-fps=30
[ $# -gt 0 ] && shift
[ -d .godot/imported ] || godot --headless --path . --import >/dev/null 2>&1
case " ${pre[*]:-} " in *" --headless "*) exec godot --path . "${pre[@]}" -- "$@";; esac
[ "$(uname)" = Darwin ] && exec godot --path . --audio-driver Dummy --resolution "$size" "${pre[@]:-}" -- "$@"     # Mac: the real Metal renderer, no virtual display
export VK_ICD_FILENAMES=${VK_ICD_FILENAMES:-/usr/share/vulkan/icd.d/lvp_icd.json}
export P992_LIGHT=${P992_LIGHT-test}; [ -n "$P992_LIGHT" ] || unset P992_LIGHT     # software rasteriser: the light rig's cheap level; P992_LIGHT= for the preset's own
exec xvfb-run -a -s "-screen 0 ${size}x24" godot --path . --audio-driver Dummy --resolution "$size" "${pre[@]:-}" -- "$@"
