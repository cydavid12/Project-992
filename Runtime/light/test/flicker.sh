#!/bin/bash
# Flicker of the resting yard, 60 frames, clock nearly frozen, app settings of `balanced`.  flicker.sh YARD sync [LIGHTDIR] | flicker.sh YARD NAME hour=21 [weather=rain wet=1 puddles=0.5] [q=high scale=0.77] [off=ssr] ...
# YARD must once have been made with yard.sh YARD STREETS_WORKTREE sync. LIGHTDIR: another copy of p992_light, for before and after. About 3 minutes a run on 4 cores.
here="$(cd "$(dirname "$0")" && pwd)"; y=$1; n=$2; shift 2
if [ "$n" = sync ]; then cp "$here/yard.gd" "$here/project.godot" "$y/"; rm -rf "$y/light"; cp -r "${1:-$here/../p992_light}" "$y/light"; rm -rf "$y"/.godot/imported/*.glsl-*
  cd "$y"; timeout 200 godot --headless --import 2>&1 | grep -iE "Parse Error|glsl.*error|SCRIPT ERROR" | sort -u | head; exit 0; fi
mkdir -p "$y/out"; rm -f "$y/out/${n}"_[0-9]*.png
"$here/yard.sh" "$y" 1700 out="$y/out/$n.png" grab=60 frames=40 q=medium size=1280x720 up=fsr2 "$@"; python3 "$here/flicker.py" "$y/out/$n" "$y/out/${n}_map.png"
