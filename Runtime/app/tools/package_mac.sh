#!/bin/bash
# Build the zip for the owner: build/Project-992-mac.zip (app, install note, licences). Runs on Linux; needs setup_linux.sh --templates.
set -euo pipefail; cd "$(dirname "$0")/.."; native/build.sh >/dev/null; diff -r ../director/paths director/paths >/dev/null || { echo 'director/paths is out of date: run tools/plug_in.sh'; exit 1; }; rm -rf build/stage; mkdir -p build/stage
for f in skyline.gd facade.gdshader pack.bin meta.json; do cmp -s ../skyline/$f skyline/$f || { echo "far skyline missing or out of date ($f): run tools/plug_in.sh"; exit 1; }; done
godot --headless --path . --import >/dev/null 2>&1
godot --headless --path . --export-release macOS "build/Project 992.zip" >build/export.log 2>&1 || { tail -20 build/export.log; exit 1; }
if grep -E '^(SCRIPT )?ERROR' build/export.log; then exit 1; fi
unzip -q "build/Project 992.zip" -d build/stage; cp package/INSTALL.txt build/stage/
python3 ../tech/check_assets.py >build/licences.log || { grep ^BAD build/licences.log; exit 1; }; cp CREDITS.txt build/stage/     # the same text travels inside the app as res://CREDITS.txt
godot --headless --path . -s tools/license.gd -- "$PWD/build/stage/LICENCES.txt" >/dev/null 2>&1
A="build/stage/Project 992.app/Contents"
for f in pack.bin meta.json facade.gdshader; do grep -qa "skyline/$f" "$A/Resources/"*.pck || { echo "far skyline not in the package: $f"; exit 1; }; done
# Worlds go into the bundle; that changes the sealed resources, so the app is signed again (ad hoc) with the same entitlements.
if [ -d ../../cache/worlds ] && [ "${NO_WORLDS:-}" = "" ]; then
  RC=$(command -v rcodesign || echo /opt/rcodesign/bin/rcodesign); [ -x "$RC" ] || { cargo install apple-codesign --locked --root /opt/rcodesign >/dev/null 2>&1; RC=/opt/rcodesign/bin/rcodesign; }
  mkdir -p "$A/Resources/worlds"; cp -r ../../cache/worlds/. "$A/Resources/worlds/"
  printf '<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">\n<plist version="1.0"><dict><key>com.apple.security.cs.disable-library-validation</key><true/></dict></plist>\n' > build/entitlements.plist
  "$RC" sign --entitlements-xml-file build/entitlements.plist "build/stage/Project 992.app" >build/sign.log 2>&1 || { tail -5 build/sign.log; exit 1; }
fi
[ -x "$A/MacOS/Project 992" ] && [ -f "$A/Frameworks/libp992.dylib" ] && [ -f "$A/_CodeSignature/CodeResources" ] && grep -q LSUIElement "$A/Info.plist" && [ -s build/stage/LICENCES.txt ] && [ -s build/stage/CREDITS.txt ] || { echo "bundle incomplete"; exit 1; }
rm -f build/Project-992-mac.zip; (cd build/stage && zip -qry -X ../Project-992-mac.zip .); s=$(stat -c%s build/Project-992-mac.zip)
[ "$s" -lt "${MAX_BYTES:-4000000000}" ] || { echo "too large: $s"; exit 1; }; echo "build/Project-992-mac.zip $s bytes"; sha256sum build/Project-992-mac.zip
