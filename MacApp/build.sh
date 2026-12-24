#!/bin/bash
# Builds, signs (ad hoc) and installs the Project 992 wallpaper app. Needs macOS 14 or later and Apple's command line tools.
#   MacApp/build.sh               build and install to ~/Applications
#   MacApp/build.sh --open        the same, then start it
#   MacApp/build.sh --no-install  leave the app in cache/app
#   MacApp/build.sh --uninstall   remove the app; scenes and settings stay
# With Xcode installed the actions for the Shortcuts app are added; with the command line tools alone they are left out and this is said.
# Installs no tools, changes no system setting and downloads nothing.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"; root="$(dirname "$here")"
name="Project 992.app"; target="$HOME/Applications/$name"
support="${P992_HOME:-$HOME/Library/Application Support/Project992}"
die() { printf 'error: %s\n' "$*" >&2; exit 1; }
say() { printf '%s\n' "$*"; }

install=1; start=0; remove=0
for a in "$@"; do case "$a" in
  --open) start=1;; --no-install) install=0;; --uninstall) remove=1;;
  -h|--help) sed -n '2,8p' "$0" | cut -c3-; exit 0;;
  *) die "unknown option $a (try --help)";;
esac; done

[ "$(uname -s)" = Darwin ] || die "this script runs on the Mac, not on $(uname -s)"
running() { pgrep -x Project992 >/dev/null 2>&1; }
if [ $install = 1 ] || [ $remove = 1 ]; then
  ! running || die "the wallpaper is running. Choose Quit in its 992 menu, then run this again."
fi
if [ $remove = 1 ]; then
  [ -d "$target" ] || die "the app is not installed in ~/Applications"
  rm -rf "$target"
  say "Removed the app. Turn off its login item in System Settings if you had switched it on."
  say "Scenes and settings are still in: $support"
  exit 0
fi

major="$(sw_vers -productVersion | cut -d. -f1)"
[ "$major" -ge 14 ] || die "macOS 14 or later is needed; this Mac has $(sw_vers -productVersion)"
xcode-select -p >/dev/null 2>&1 || die "Apple's command line tools are missing. Install them with: xcode-select --install"
swift="$(xcrun --find swift 2>/dev/null)" || die "Swift was not found in the command line tools. Reinstall them with: xcode-select --install"
[ "$(df -Pk "$root" | awk 'NR==2 {print $4}')" -ge 3000000 ] || die "at least 3 GB of free disk space is needed to build"

say "Building (the first time takes a few minutes)"
log="$root/cache/app/build.log"; mkdir -p "$root/cache/app"
for product in Project992 p992-import; do
  "$swift" build -c release --package-path "$here" --product "$product" >"$log" 2>&1 || {
    grep -E 'error:' "$log" | sort -u | head -20 >&2 || true
    die "the build failed. The full log is $log"; }
done
bin="$("$swift" build -c release --package-path "$here" --show-bin-path)"

# Sounds are generated, not stored. They need numpy, which Blender includes.
sounds="$root/cache/audio"
sounds_ready() {
  [ -f "$root/Audio/manifest.json" ] || return 1
  sed -n 's/.*"file": "\([^"]*\)".*/\1/p' "$root/Audio/manifest.json" | while read -r f; do [ -s "$sounds/$f" ] || exit 1; done
}
if ! sounds_ready; then
  for p in /usr/bin/python3 /Applications/Blender.app/Contents/Resources/*/python/bin/python3*; do
    [ -x "$p" ] && "$p" -c 'import numpy' 2>/dev/null || continue
    say "Generating sounds"
    "$p" "$root/Audio/synth.py" --out "$sounds" >>"$log" 2>&1 || say "warning: the sounds could not be generated; see $log"
    break
  done
fi

app="$root/cache/app/$name"
rm -rf "$app"; mkdir -p "$app/Contents/MacOS" "$app/Contents/Resources"
cp "$bin/Project992" "$bin/p992-import" "$app/Contents/MacOS/"
cp "$here/Shaders/Compositor.metal" "$app/Contents/Resources/"
if sounds_ready; then
  mkdir "$app/Contents/Resources/Audio"
  cp "$root/Audio/manifest.json" "$sounds"/*.wav "$app/Contents/Resources/Audio/"
else
  say "warning: built without sound, because no Python with numpy was found. Install Blender and run this again to add it."
fi
cat > "$app/Contents/Info.plist" <<'P'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
<key>CFBundleIdentifier</key><string>local.project992.wallpaper</string>
<key>CFBundleName</key><string>Project 992</string>
<key>CFBundleExecutable</key><string>Project992</string>
<key>CFBundlePackageType</key><string>APPL</string>
<key>CFBundleShortVersionString</key><string>1.0</string>
<key>CFBundleVersion</key><string>1</string>
<key>LSMinimumSystemVersion</key><string>14.0</string>
<key>LSUIElement</key><true/>
<key>NSHighResolutionCapable</key><true/>
<key>NSSupportsAutomaticGraphicsSwitching</key><true/>
</dict></plist>
P
plutil -lint -s "$app/Contents/Info.plist" || die "Info.plist is damaged"

# The Shortcuts app finds the actions through Metadata.appintents. Only Xcode has the tool that writes it. Whatever goes wrong here, the
# app is finished without it. The sources are compiled once more on the side, so the app itself is not built any differently.
shortcuts() (
  set -e
  xcode=""
  for d in "$(xcode-select -p)" /Applications/Xcode.app/Contents/Developer; do
    if [ -x "$d/Toolchains/XcodeDefault.xctoolchain/usr/bin/appintentsmetadataprocessor" ]; then xcode="$d"; break; fi
  done
  [ -n "$xcode" ] || { echo "Xcode is not installed"; exit 3; }
  export DEVELOPER_DIR="$xcode"
  chain="$xcode/Toolchains/XcodeDefault.xctoolchain"; triple="arm64-apple-macos14.0"
  [ "$(uname -m)" = arm64 ] || triple="x86_64-apple-macos14.0"
  sdk="$(xcrun --sdk macosx --show-sdk-path)"; version="$(xcodebuild -version | awk '/Build version/ {print $3}')"
  work="$root/cache/app/shortcuts"; rm -rf "$work"; mkdir -p "$work/out"; cd "$work"
  echo '["AnyResolverProviding","AppEntity","AppEnum","AppExtension","AppIntent","AppIntentsPackage","AppShortcutProviding","AppShortcutsProvider","DynamicOptionsProvider","EntityQuery","ExtensionPointDefining","IntentValueQuery","Resolver","TransientEntity"]' > protocols.json
  ls "$here"/Sources/Project992/*.swift > sources.txt
  "$(dirname "$swift")/swiftc" -sdk "$sdk" -target "$triple" -parse-as-library -whole-module-optimization -module-name Project992 -swift-version 5 \
    -I "$bin" -I "$bin/Modules" -emit-const-values -Xfrontend -const-gather-protocols-file -Xfrontend protocols.json \
    -c "$here"/Sources/Project992/*.swift -o Project992.o
  ls "$work"/*.swiftconstvalues > values.txt
  "$chain/usr/bin/appintentsmetadataprocessor" --output "$work/out" --toolchain-dir "$chain" --module-name Project992 --sdk-root "$sdk" \
    --xcode-version "$version" --platform-family macOS --deployment-target 14.0 --bundle-identifier local.project992.wallpaper --target-triple "$triple" \
    --binary-file "$app/Contents/MacOS/Project992" --source-file-list "$work/sources.txt" --swift-const-vals-list "$work/values.txt" --force
  [ -s "$work/out/Metadata.appintents/extract.actionsdata" ] || { echo "Apple's tool wrote no actions"; exit 4; }
  cp -R "$work/out/Metadata.appintents" "$app/Contents/Resources/"
)
set +e; shortcuts >"$root/cache/app/shortcuts.log" 2>&1; code=$?; set -e     # not `||`: that would switch off the stop at the first failure inside
case $code in
  0) say "Actions for the Shortcuts app added";;
  3) say "Built without actions for the Shortcuts app: they need Xcode, which is not installed. Everything else works.";;
  *) rm -rf "$app/Contents/Resources/Metadata.appintents"
     say "Built without actions for the Shortcuts app: preparing them failed, see $root/cache/app/shortcuts.log. Everything else works.";;
esac
codesign --force --sign - "$app/Contents/MacOS/p992-import" 2>>"$log" && codesign --force --sign - "$app" 2>>"$log" \
  && codesign --verify --strict "$app" 2>>"$log" || die "signing failed; see $log"

if [ $install = 0 ]; then say "Built: $app"; exit 0; fi
mkdir -p "$HOME/Applications"
rm -rf "$target.new"; cp -R "$app" "$target.new" || die "could not copy the app to ~/Applications"
rm -rf "$target"; mv "$target.new" "$target"
say "Installed: $target"
say "Install finished scenes with: \"$target/Contents/MacOS/p992-import\" <pack folder>"
if [ $start = 1 ]; then open "$target"; else say "Start it with: open \"$target\""; fi
