#!/bin/bash
# Build the zip for the owner: build/Project-992-mac.zip (app, install note, licences). Runs on Linux; needs setup_linux.sh --templates.
set -euo pipefail; cd "$(dirname "$0")/.."; native/build.sh >/dev/null; rm -rf build/stage; mkdir -p build/stage
godot --headless --path . --import >/dev/null 2>&1
godot --headless --path . --export-release macOS "build/Project 992.zip" >build/export.log 2>&1 || { tail -20 build/export.log; exit 1; }
if grep -E '^(SCRIPT )?ERROR' build/export.log; then exit 1; fi
unzip -q "build/Project 992.zip" -d build/stage; cp package/INSTALL.txt build/stage/
godot --headless --path . -s tools/license.gd -- "$PWD/build/stage/LICENCES.txt" >/dev/null 2>&1
A="build/stage/Project 992.app/Contents"
[ -x "$A/MacOS/Project 992" ] && [ -f "$A/Frameworks/libp992.dylib" ] && [ -f "$A/_CodeSignature/CodeResources" ] && grep -q LSUIElement "$A/Info.plist" && [ -s build/stage/LICENCES.txt ] || { echo "bundle incomplete"; exit 1; }
rm -f build/Project-992-mac.zip; (cd build/stage && zip -qry -X ../Project-992-mac.zip .); s=$(stat -c%s build/Project-992-mac.zip)
[ "$s" -lt 100000000 ] || { echo "too large: $s"; exit 1; }; echo "build/Project-992-mac.zip $s bytes"; sha256sum build/Project-992-mac.zip
