#!/bin/bash
# Install Godot 4.8 stable for the runtime tracks (Linux x86_64) with a software Vulkan driver. --templates also gets the 1.3 GB export templates.
set -euo pipefail
B=https://godot-releases.nbg1.your-objectstorage.com/4.8-stable; D=/opt/godot/dl; mkdir -p $D
# SHA-512 from releases/godot-4.8-stable.json in godotengine/godot-builds.
ENGINE=3b56f9fe8f0ea24c9af9ed820d6f7897664aef4aa0fba5fa8cfc2ed6022782bba1a7a1ca69b940e680b0e942b3e154c651db1609c9eb9c96f31f2fad8352193b
TEMPL=1a9f118018565249d83751c9278940b08c1c00bf5c02951a55741a122cefed497fe7178832ec3818b3887f7adab03b0e4f07b0526080325292d2a08679f7e307
get() { [ -f "$D/$1" ] || curl -fsS -o "$D/$1" "$B/$1"; echo "$2  $D/$1" | sha512sum -c - >/dev/null || { echo "checksum mismatch: $1"; exit 1; }; }
[ -f /usr/share/vulkan/icd.d/lvp_icd.json ] || { apt-get update -qq; DEBIAN_FRONTEND=noninteractive apt-get install -y -qq mesa-vulkan-drivers libvulkan1 xvfb libxcursor1 libxinerama1 libxrandr2 libxi6 libxkbcommon0 libasound2t64 >/dev/null; } &
get Godot_v4.8-stable_linux.x86_64.zip $ENGINE
unzip -qo $D/Godot_v4.8-stable_linux.x86_64.zip -d /opt/godot; ln -sf /opt/godot/Godot_v4.8-stable_linux.x86_64 /usr/local/bin/godot
if [ "${1:-}" = "--templates" ]; then
  get Godot_v4.8-stable_export_templates.tpz $TEMPL; T=~/.local/share/godot/export_templates/4.8.stable; mkdir -p "$T"
  unzip -qjo $D/Godot_v4.8-stable_export_templates.tpz templates/macos.zip templates/version.txt templates/icudt_godot.dat -d "$T"
fi
wait; godot --version
