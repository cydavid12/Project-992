#!/bin/bash
# One command for the Mac: checks it, fetches the free (CC0) assets, times real frames, prints an estimate, then renders and installs every place.
#   Tools/setup-mac.sh             everything; asks once before the long render
#   Tools/setup-mac.sh --yes       the same without asking
#   Tools/setup-mac.sh --check     stop after the timing and the estimate
# Installs no programs and changes no system setting. After any interruption run it again, or Tools/render_mac.sh.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"; root="$(dirname "$here")"
die() { printf '\nSTOPPED: %s\n' "$*" >&2; exit 1; }
say() { printf '\n== %s\n' "$*"; }
ask=1; only_check=0
for a in "$@"; do case "$a" in
  --yes) ask=0;; --check) only_check=1;; -h|--help) sed -n '2,6p' "$0" | cut -c3-; exit 0;; *) die "unknown option $a (try --help)";;
esac; done

say "Checking this Mac"
[ "$(uname -s)" = Darwin ] || die "this script runs on the Mac, not on $(uname -s)"
[ "$(sysctl -n hw.optional.arm64 2>/dev/null || echo 0)" = 1 ] || die "a Mac with an Apple chip is needed"
major="$(sw_vers -productVersion | cut -d. -f1)"
[ "$major" -ge 14 ] || die "macOS 14 or later is needed; this Mac has $(sw_vers -productVersion)"
memory=$(( $(sysctl -n hw.memsize) / 1073741824 ))
[ "$memory" -ge 16 ] || echo "warning: $memory GB of memory; the scenes were planned for 16 GB and may fail"
free=$(( $(df -Pk "$root" | awk 'NR==2 {print $4}') / 1000000 ))
[ "$free" -ge 50 ] || die "$free GB are free and 50 GB are needed (assets, about 25 GB of frames at a time, finished clips, 15 GB reserve)"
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

say "Building the installer for finished clips"
mkdir -p "$root/cache/app"
xcrun swift build -c release --package-path "$root/MacApp" --product p992-import >"$root/cache/app/import-build.log" 2>&1 ||
  echo "warning: it does not build yet (see cache/app/import-build.log). Rendering works without it; install later with Tools/render_mac.sh install"

say "Fetching assets"
"$here/render_mac.sh" fetch
"$here/render_mac.sh" check

say "Timing real frames at 2560x1664 (the first run also prepares the graphics code and can take many minutes)"
"$here/render_mac.sh" time --first
[ $only_check = 0 ] || exit 0

if [ $ask = 1 ] && [ -t 0 ]; then
  printf '\nKeep the Mac plugged in, open and well aired. You can stop at any time with Ctrl-C and run this again.\nStart now? [y/N] '
  read -r answer
  case "$answer" in y|Y|yes) ;; *) echo "Nothing started. Run Tools/render_mac.sh when you are ready."; exit 0;; esac
fi
exec "$here/render_mac.sh"
