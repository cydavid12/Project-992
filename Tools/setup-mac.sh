#!/bin/bash
# THE one command for the Mac: checks it, builds and installs the wallpaper app, fetches the free (CC0) assets, times real frames,
# prints an estimate for the base and for the events, asks once, then renders and installs every place.
#   Tools/setup-mac.sh             everything; asks once before the long render
#   Tools/setup-mac.sh --yes       the same without asking: base first, then the events
#   Tools/setup-mac.sh --check     stop after the timing and the estimate
#   Tools/setup-mac.sh --size 3024x1964   render at this size instead of the main display's own pixels; `--size auto` goes back to the display
#   Tools/setup-mac.sh --no-saver  do not build the screen saver
# Two helper packages (Pillow, SciPy) go into cache/python inside this folder; deleting that folder removes them.
# Changes no system setting. After any interruption run it again, or Tools/render_mac.sh.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"; root="$(dirname "$here")"
die() { printf '\nSTOPPED: %s\n' "$*" >&2; exit 1; }
say() { printf '\n== %s\n' "$*"; }
ask=1; only_check=0; saver=1; size=()
while [ $# -gt 0 ]; do case "$1" in
  --yes) ask=0;; --check) only_check=1;; --no-saver) saver=0;;
  --size) [ $# -ge 2 ] || die "--size needs WIDTHxHEIGHT or auto"; size=(--size "$2"); shift;;
  -h|--help) sed -n '2,10p' "$0" | cut -c3-; exit 0;; *) die "unknown option $1 (try --help)";;
esac; shift; done

say "Checking this Mac"
[ "$(uname -s)" = Darwin ] || die "this script runs on the Mac, not on $(uname -s)"
[ "$(sysctl -n hw.optional.arm64 2>/dev/null || echo 0)" = 1 ] || die "a Mac with an Apple chip is needed"
major="$(sw_vers -productVersion | cut -d. -f1)"
[ "$major" -ge 14 ] || die "macOS 14 or later is needed; this Mac has $(sw_vers -productVersion)"
memory=$(( $(sysctl -n hw.memsize) / 1073741824 ))
[ "$memory" -ge 16 ] || echo "warning: $memory GB of memory; the scenes were planned for 16 GB and may fail"
free=$(( $(df -Pk "$root" | awk 'NR==2 {print $4}') / 1000000 ))
[ "$free" -ge 70 ] || die "$free GB are free and 70 GB are needed (assets, up to 45 GB of frames at a time, finished clips, 15 GB reserve)"
xcode-select -p >/dev/null 2>&1 || die "Apple's command line tools are missing. Install them with: xcode-select --install"
xcrun --find swiftc >/dev/null 2>&1 || die "Swift is missing from the command line tools. Reinstall them with: xcode-select --install"
blender=""
for b in "${BLENDER:-}" /Applications/Blender.app/Contents/MacOS/Blender "$HOME/Applications/Blender.app/Contents/MacOS/Blender"; do
  if [ -n "$b" ] && [ -x "$b" ] && "$b" --version 2>/dev/null | grep -q '^Blender 5\.1\.2'; then blender="$b"; break; fi
done
[ -n "$blender" ] || die "Blender 5.1.2 was not found. Download the macOS Apple Silicon version from
  https://download.blender.org/release/Blender5.1/
drag Blender to Applications, open it once, quit it, and run this command again."
export BLENDER="$blender"
echo "macOS $(sw_vers -productVersion), $memory GB memory, $free GB free, $blender"

say "Helper packages for preparing textures"
echo "Pillow and SciPy, two free and widely used Python packages, are needed to prepare signs, textures and plants.
They are downloaded from pypi.org in fixed versions, checked against the checksums in Tools/pack_requirements.txt, and put into
  $root/cache/python
Nothing is added to macOS, to Blender or to any other Python. To remove them, delete that folder."
"$here/render_mac.sh" packages

say "Building the wallpaper app"
"$root/MacApp/build.sh" || echo "warning: the app was not built or installed (reason above). Rendering works without it. When it builds, run
  MacApp/build.sh && Tools/render_mac.sh install"

say "Picture size"
"$here/render_mac.sh" size ${size[@]+"${size[@]}"}

if [ $saver = 1 ]; then
  say "Building the screen saver (optional)"
  "$root/MacApp/build-saver.sh" || echo "note: the screen saver was not built (reason above). Nothing else needs it; to try again: MacApp/build-saver.sh"
fi

say "Fetching assets (several GB the first time)"
"$here/render_mac.sh" fetch
"$here/render_mac.sh" check

say "Timing real frames at that size (the first run also prepares the graphics code and can take many minutes)"
"$here/render_mac.sh" time --first
[ $only_check = 0 ] || exit 0

if [ $ask = 1 ] && [ -t 0 ]; then
  printf '\nKeep the Mac plugged in, open and well aired. You can stop at any time with Ctrl-C and run this again.\nThe base is always rendered first; events can also be added on any later day.\n  a  all: base, then events\n  b  base only (later: Tools/render_mac.sh run --events-only)\n  n  not now\nStart? [a/b/N] '
  read -r answer
  case "$answer" in a|A|y|Y|yes) ;; b|B) exec "$here/render_mac.sh" run --base-only;; *) echo "Nothing started. Run Tools/render_mac.sh when you are ready."; exit 0;; esac
fi
exec "$here/render_mac.sh"
