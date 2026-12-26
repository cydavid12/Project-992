#!/bin/bash
# Records and measures the sound part in set situations:  Runtime/venue/tests/listen.sh <absolute folder> [--only=name]     about 5 s of processor time per situation; Linux: xvfb
# A throwaway project with a window of 64 x 64: movie mode writes every picture, and the app's own size cost a hundred times the sound.
set -euo pipefail; R=$(cd "$(dirname "$0")/../../.." && pwd); O=$1; shift; T=$(mktemp -d); trap 'rm -rf "$T"' EXIT; mkdir -p "$O" "$T/venue/assets" "$T/director" "$T/core"
printf 'config_version=5\n[application]\nconfig/name="listen"\n[display]\nwindow/size/viewport_width=64\nwindow/size/viewport_height=64\n[rendering]\nrenderer/rendering_method="gl_compatibility"\n' > "$T/project.godot"
cp "$R"/Runtime/venue/godot/sound* "$T/venue/"; ln -s "$R/Runtime/app/venue/assets/sounds" "$T/venue/assets/sounds"; cp "$R/Runtime/app/director/porsche.gd" "$T/director/"; cp "$R/Runtime/app/core/options.gd" "$T/core/"; cp "$R/Runtime/venue/tests/listen.gd" "$T/"
run() { if [ "$(uname)" = Darwin ]; then "$@"; else xvfb-run -a -s "-screen 0 320x200x24" "$@"; fi; }
"${GODOT:-godot}" --headless --path "$T" --import > /dev/null 2>&1 || true
run "${GODOT:-godot}" --audio-driver Dummy --rendering-method gl_compatibility --resolution 64x64 --fixed-fps 30 --write-movie "$T/x.avi" --path "$T" -s listen.gd -- "--out=$O" "$@" 2>&1 | grep -E "voices|flash|ERROR|error" | grep -v vsync || true
python3 "$R/Runtime/venue/tests/listen.py" "$O"
