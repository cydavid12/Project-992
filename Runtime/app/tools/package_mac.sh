#!/bin/bash
# Build the zip for the owner: build/Project-992-mac.zip (app, install note, licences). Runs on Linux; needs setup_linux.sh --templates.
set -euo pipefail; cd "$(dirname "$0")/.."; native/build.sh >/dev/null; diff -r ../director/paths director/paths >/dev/null || { echo 'director/paths is out of date: run tools/plug_in.sh'; exit 1; }; rm -rf build/stage; mkdir -p build/stage
godot --headless --path . --import >/dev/null 2>&1
godot --headless --path . --export-release macOS "build/Project 992.zip" >build/export.log 2>&1 || { tail -20 build/export.log; exit 1; }
if grep -E '^(SCRIPT )?ERROR' build/export.log; then exit 1; fi
unzip -q "build/Project 992.zip" -d build/stage; cp package/INSTALL.txt build/stage/
godot --headless --path . -s tools/license.gd -- "$PWD/build/stage/LICENCES.txt" >/dev/null 2>&1
A="build/stage/Project 992.app/Contents"
# Only Miami goes into the bundle. Other places in the cache are not this build. Adding files changes the sealed resources, so the app is signed again (ad hoc).
if [ -d ../../cache/worlds ] && [ "${NO_WORLDS:-}" = "" ]; then
  RC=$(command -v rcodesign || echo /opt/rcodesign/bin/rcodesign); [ -x "$RC" ] || { cargo install apple-codesign --locked --root /opt/rcodesign >/dev/null 2>&1; RC=/opt/rcodesign/bin/rcodesign; }
  mkdir -p "$A/Resources/worlds"
  python3 tools/pack_check.py plan ../../cache/worlds "$A/Resources/worlds" || exit 1 # stops when the road graph and the city do not belong together
  if [ -d "$A/Resources/worlds/miami" ]; then
    printf '<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">\n<plist version="1.0"><dict><key>com.apple.security.cs.disable-library-validation</key><true/></dict></plist>\n' > build/entitlements.plist
    "$RC" sign --entitlements-xml-file build/entitlements.plist "build/stage/Project 992.app" >build/sign.log 2>&1 || { tail -5 build/sign.log; exit 1; }
  fi
fi
[ -x "$A/MacOS/Project 992" ] && [ -f "$A/Frameworks/libp992.dylib" ] && [ -f "$A/_CodeSignature/CodeResources" ] && grep -q LSUIElement "$A/Info.plist" && [ -s build/stage/LICENCES.txt ] || { echo "bundle incomplete"; exit 1; }
python3 tools/pack_check.py scan build/stage || exit 1
python3 tools/pack_check.py sizes build/stage | tee build/stage/SIZES.txt >/dev/null
rm -f build/Project-992-mac.zip; (cd build/stage && zip -qry -X ../Project-992-mac.zip .); s=$(stat -c%s build/Project-992-mac.zip)
[ "$s" -lt "${MAX_BYTES:-4000000000}" ] || { echo "too large: $s"; exit 1; }
echo "zip_bytes $s" | tee -a build/stage/SIZES.txt >/dev/null; cp build/stage/SIZES.txt build/SIZES.txt
echo "build/Project-992-mac.zip $s bytes"; sha256sum build/Project-992-mac.zip; cat build/SIZES.txt
