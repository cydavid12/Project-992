#!/bin/bash
# Builds, signs (ad hoc) and installs the Project 992 screen saver. Needs macOS 14 or later and Apple's command line tools.
#   MacApp/build-saver.sh               build and install to ~/Library/Screen Savers
#   MacApp/build-saver.sh --no-install  leave it in cache/app
#   MacApp/build-saver.sh --uninstall   remove it; scenes and settings stay
# Never run on a Mac yet. Tools/setup-mac.sh runs it as an optional step. It plays the scenes that are installed for the wallpaper app.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"; root="$(dirname "$here")"
name="Project 992.saver"; target="$HOME/Library/Screen Savers/$name"
die() { printf 'error: %s\n' "$*" >&2; exit 1; }
[ $# -le 1 ] || die "one option at most"
case "${1:-}" in ""|--no-install|--uninstall) ;; -h|--help) sed -n '2,6p' "$0" | cut -c3-; exit 0;; *) die "unknown option $1 (try --help)";; esac
[ "$(uname -s)" = Darwin ] || die "this script runs on the Mac, not on $(uname -s)"
if [ "${1:-}" = --uninstall ]; then
  [ -d "$target" ] || die "the screen saver is not installed"
  rm -rf "$target"; echo "Removed the screen saver."; exit 0
fi
[ "$(sw_vers -productVersion | cut -d. -f1)" -ge 14 ] || die "macOS 14 or later is needed"
swift="$(xcrun --find swift 2>/dev/null)" || die "Apple's command line tools are missing. Install them with: xcode-select --install"
mkdir -p "$root/cache/app"; log="$root/cache/app/build-saver.log"
"$swift" build -c release --package-path "$here" --product P992Saver >"$log" 2>&1 || {
  grep -E 'error:' "$log" | sort -u | head -20 >&2 || true; die "the build failed. The full log is $log"; }
bin="$("$swift" build -c release --package-path "$here" --show-bin-path)"
saver="$root/cache/app/$name"
rm -rf "$saver"; mkdir -p "$saver/Contents/MacOS" "$saver/Contents/Resources"
cp "$bin/libP992Saver.dylib" "$saver/Contents/MacOS/Project992Saver"
cp "$here/Shaders/Compositor.metal" "$saver/Contents/Resources/"
cat > "$saver/Contents/Info.plist" <<'P'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
<key>CFBundleIdentifier</key><string>local.project992.saver</string>
<key>CFBundleName</key><string>Project 992</string>
<key>CFBundleExecutable</key><string>Project992Saver</string>
<key>CFBundlePackageType</key><string>BNDL</string>
<key>CFBundleShortVersionString</key><string>1.0</string>
<key>CFBundleVersion</key><string>1</string>
<key>LSMinimumSystemVersion</key><string>14.0</string>
<key>NSPrincipalClass</key><string>P992SaverView</string>
</dict></plist>
P
plutil -lint -s "$saver/Contents/Info.plist" || die "Info.plist is damaged"
codesign --force --sign - "$saver" 2>>"$log" && codesign --verify --strict "$saver" 2>>"$log" || die "signing failed; see $log"
[ "${1:-}" = --no-install ] && { echo "Built: $saver"; exit 0; }
mkdir -p "$HOME/Library/Screen Savers"
rm -rf "$target.new"; cp -R "$saver" "$target.new"; rm -rf "$target"; mv "$target.new" "$target"
echo "Installed. Choose Project 992 in System Settings, Screen Saver."
