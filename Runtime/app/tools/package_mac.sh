#!/bin/bash
# The zip that may leave this machine: build/Project-992-mac.zip (app, install note, credits, licences). make_app_mac.sh makes the app; here come the strict checks.
set -euo pipefail; cd "$(dirname "$0")/.."
python3 ../tech/check_assets.py > /dev/null || { python3 ../tech/check_assets.py | grep ^BAD; exit 1; }
tools/make_app_mac.sh --no-test "$@"
S=build/zip; rm -rf "$S"; mkdir -p "$S"; mv "build/Project 992.app" "$S/"; cp package/INSTALL.txt CREDITS.txt "$S/"
"${GODOT:-godot}" --headless --path . -s tools/license.gd -- "$PWD/$S/LICENCES.txt" >/dev/null 2>&1; [ -s "$S/LICENCES.txt" ] || { echo "no licence text"; exit 1; }
python3 tools/pack_check.py pck "$S/Project 992.app/Contents/Resources/"*.pck --strict | grep ^error && exit 1
python3 tools/pack_check.py scan "$S"
cp build/SIZES.txt "$S/"; rm -f build/Project-992-mac.zip; (cd "$S" && zip -qry -X ../Project-992-mac.zip .); mv "$S/Project 992.app" build/; rm -rf "$S"
s=$(wc -c < build/Project-992-mac.zip | tr -d ' '); echo "zip_bytes $s" >> build/SIZES.txt
[ "$s" -lt "${MAX_BYTES:-4000000000}" ] || { echo "too large: $s"; exit 1; }
echo "build/Project-992-mac.zip $s bytes"; (sha256sum build/Project-992-mac.zip 2>/dev/null || shasum -a 256 build/Project-992-mac.zip); cat build/SIZES.txt
