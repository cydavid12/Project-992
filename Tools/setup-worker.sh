#!/usr/bin/env bash
# One-step setup of a cloud worker (Linux x86_64): Blender 5.1.2, Python packages, CC0 assets. Repeatable.
#   Tools/setup-worker.sh [LOCATION]    LOCATION limits the shared assets to one place
set -euo pipefail
cd "$(dirname "$0")/.."
V=5.1.2; DIR="${BLENDER_HOME:-/opt/blender}"; NAME="blender-$V-linux-x64.tar.xz"
SHA="aaccb355f50183979b698bcce7467103a76261b5fa59f4972295842662a285fb"
if ! "$DIR/blender" --version 2>/dev/null | grep -q "Blender $V"; then
  [ ! -e "$DIR" ] || { echo "$DIR exists but is not Blender $V" >&2; exit 1; }
  W="$(mktemp -d)"; trap 'rm -rf "$W"' EXIT
  curl -fL --retry 3 -sS -o "$W/$NAME" "https://download.blender.org/release/Blender${V%.*}/$NAME"
  echo "$SHA  $W/$NAME" | sha256sum -c -
  mkdir -p "$DIR"; tar xJf "$W/$NAME" -C "$DIR" --strip-components=1 --no-same-owner
fi
python3 -m pip install -q numpy scipy pillow opencv-python-headless shapely 2>&1 | grep -v WARNING || true
missing=0
for l in libxi6 libxxf86vm1 libxfixes3 libxrender1 libgl1 libxkbcommon0 libsm6 libice6; do dpkg -s $l >/dev/null 2>&1 || missing=1; done
if [ $missing = 1 ]; then apt-get update -qq && apt-get install -y -qq libxi6 libxxf86vm1 libxfixes3 libxrender1 libgl1 libxkbcommon0 libsm6 libice6 >/dev/null; fi
ORDER="nocturne norway iceland swiss-alps amalfi elysium miami dubai new-york tokyo"   # tunnels use the neighbours' materials
places=("${1:-}")
if [ -n "${1:-}" ]; then prev=tokyo; found=; for p in $ORDER nocturne; do [ -n "$found" ] && { places+=("$p"); found=; break; }; [ "$p" = "$1" ] && { places+=("$prev"); found=1; }; prev=$p; done; fi
for p in "${places[@]}"; do python3 Tools/fetch_polyhaven.py ${p:+--use "$p"} | tail -1; done || echo "some shared assets were skipped or failed: run Tools/fetch_polyhaven.py to see which"
[ ! -f World/terrain_fetch_assets.py ] || python3 World/terrain_fetch_assets.py | tail -1
# All places share the same sky photographs (the clear sky is qwantani_sunset_puresky), so LOCATION does not limit these.
python3 World/sky_fetch.py | tail -1 || echo "run python3 World/sky_fetch.py again: a sky raises FileNotFoundError without its photograph" >&2
# Scanned firs, pines, shrubs, grass and moss (about 1.9 GB once, 257 MB kept).
case "${1:-all}" in
  all|swiss-alps|norway|amalfi|elysium|miami|iceland|tokyo)
    BLENDER="$DIR/blender" World/vegetation_setup.sh | tail -1 || echo "scanned plants are incomplete: run World/vegetation_setup.sh again" >&2;;
esac
"$DIR/blender" -b --factory-startup --python-expr "import bpy; print('blender ready', bpy.app.version_string)" 2>/dev/null | grep ready
