#!/bin/bash
# Puts the shop fronts into a city that is already built: only tiles with shops are made again, the prepared state is kept (nothing moves, only the look of ground floors changes).
#   Runtime/venue/rebuild_fronts.sh miami [jobs]     then the pack with new materials: Runtime/worldgen/godot/pack.gd as in worldgen/build.sh, with --mats
set -euo pipefail; cd "$(dirname "$0")/../.."; s=${1:-miami}
python3 Runtime/worldgen/wg_textures.py "$s"                              # unpacks the three pictures and says so when one is missing
P992_KEEP_STATE=1 python3 Runtime/worldgen/wg_tiles.py "$s" --shops --jobs "${2:-4}"
