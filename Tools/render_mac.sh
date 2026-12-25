#!/bin/bash
# Renders the places, or shows how far it is. Safe to stop (Ctrl-C, restart, power cut) and start again.
#   Tools/render_mac.sh            go on rendering          Tools/render_mac.sh status     how far it is
#   Tools/render_mac.sh time       time one frame per place  Tools/render_mac.sh --help     all options
#   Tools/render_mac.sh plan           films still to make, in order
#   Tools/render_mac.sh run --hours 8  stop by itself after 8 hours
#   Tools/render_mac.sh run --chapter PLACE/ID     only this chapter; with --fresh it is filmed again
#   Tools/render_mac.sh run --base-only     loops and tunnels, no events
#   Tools/render_mac.sh run --events-only   add events later; the loops are not rendered again
#   Tools/render_mac.sh size                which picture size, from the main display; size --size WxH chooses by hand
set -euo pipefail
export PYTHONDONTWRITEBYTECODE=1   # never write into Blender.app
here="$(cd "$(dirname "$0")" && pwd)"
for b in "${BLENDER:-}" "/Applications/Blender.app/Contents/MacOS/Blender" "$HOME/Applications/Blender.app/Contents/MacOS/Blender" /opt/blender/blender; do
  [ -n "$b" ] && [ -x "$b" ] || continue
  for p in "$(dirname "$b")"/../Resources/5.1/python/bin/python3.* "$(dirname "$b")"/5.1/python/bin/python3.*; do
    if [ -x "$p" ] && [ "${p%-config}" = "$p" ]; then export BLENDER="$b"; exec "$p" "$here/pack_run.py" "$@"; fi
  done
done
echo "Blender 5.1.2 was not found. Download it from https://download.blender.org/release/Blender5.1/ and drag it to Applications." >&2
exit 1
