#!/bin/bash
# One command from the checkout to a finished app:  Runtime/app/tools/make_app_mac.sh [--install] [--rebuild] [--no-test] [--seconds=60]
# Checks what is there, puts every part in, exports, adds the Miami city, signs (ad hoc, no account), starts it once as a self test.
# The last line is "READY <path in the project>" or "STOP <reason>". Logs: Runtime/app/build/log.
#   --install   then copies it to Applications and opens it        --rebuild   build cars and people again when their sources are newer
#   --no-test   without the start (Linux cannot start it)          NO_WORLDS=1 without the city (for tests of this script)
# Works with the bash 3.2 of macOS. No admin rights, nothing of macOS security is changed. On Linux everything but the start runs too.
set -uo pipefail
cd "$(dirname "$0")/.." || exit 1; APP=$PWD; R=$(cd ../.. && pwd); B=$APP/build; L=$B/log; mkdir -p "$L" "$B/bin"
install=; rebuild=; test=1; secs=60
for a in "$@"; do case $a in --install) install=1;; --rebuild) rebuild=1;; --no-test) test=;; --seconds=*) secs=${a#*=};; *) echo "STOP unknown option $a"; exit 1;; esac; done
stop() { echo "STOP $*"; exit 1; }
say() { echo "[$(date +%H:%M:%S)] $*"; }
mac=; [ "$(uname)" = Darwin ] && mac=1
first_line() { head -1 "$1" | cut -c1-200; }

# ---- what is needed
if [ -n "$mac" ]; then
  [ "$(uname -m)" = arm64 ] || stop "this Mac has no Apple silicon"
  v=$(sw_vers -productVersion | cut -d. -f1); [ "$v" -ge 13 ] || stop "macOS 13 or later is needed"
  xcode-select -p >/dev/null 2>&1 || stop "Apple's command line tools are missing: xcode-select --install"
  T="$HOME/Library/Application Support/Godot/export_templates/4.8.stable"
  pgrep -f "Project 992.app/Contents/MacOS" >/dev/null 2>&1 && stop "Project 992 is running: open it again, choose Quit, then start this script again"
else T="$HOME/.local/share/godot/export_templates/4.8.stable"; fi
G=${GODOT:-$(command -v godot || true)}; [ -n "$G" ] && [ -x "$G" ] || stop "Godot was not found: put godot in the PATH, or GODOT=<path> before the command"
export GODOT=$G
case $("$G" --version 2>/dev/null | tail -1) in 4.8.stable*) ;; *) stop "Godot 4.8 stable is needed, found $("$G" --version 2>/dev/null | tail -1)";; esac
[ -f "$T/macos.zip" ] || stop "the export templates of Godot 4.8 are missing (macos.zip in $T)"
PY=$(command -v python3) || stop "python3 is missing"
for c in clang rsync unzip; do command -v $c >/dev/null || stop "$c is missing"; done
# The other scripts call godot and timeout by name: give them both, only for this run.
printf '#!/bin/bash\nexec "%s" "$@"\n' "$G" > "$B/bin/godot"; chmod +x "$B/bin/godot"
command -v timeout >/dev/null || { printf '#!/bin/bash\nt=$1; shift; exec perl -e '"'"'alarm shift; exec @ARGV or die'"'"' "$t" "$@"\n' > "$B/bin/timeout"; chmod +x "$B/bin/timeout"; }
export PATH="$B/bin:$PATH"
W=$R/cache/worlds/miami
if [ -z "${NO_WORLDS:-}" ]; then
  [ -f "$W/world.json" ] || stop "the city is not built: P992_MATS=1 Runtime/worldgen/build.sh miami all"
  need=$(( $(du -skL "$W" | cut -f1) * 3 / 1048576 + 6 )); free=$(( $(df -Pk "$B" | tail -1 | awk '{print $4}') / 1048576 )); [ "$free" -ge "$need" ] || stop "$need GB of free space are needed, $free GB are there"
fi

# ---- put every part in
say "1/5 putting the parts together"
if [ -n "$rebuild" ]; then unset P992_AS_BUILT; else export P992_AS_BUILT=1; fi
[ -n "$mac" ] && ulimit -n 8192 2>/dev/null
bash tools/plug_in.sh > "$L/plug_in.log" 2>&1 || stop "plug_in.sh failed: $(tail -1 "$L/plug_in.log")"
if [ -z "${ALLOW_MISSING:-}" ] && grep -q MISSING "$L/plug_in.log"; then stop "not built yet: $(grep MISSING "$L/plug_in.log" | awk '{printf "%s ", $1}')(commands in Runtime/app/build/log/plug_in.log)"; fi
grep -E 'SCRIPT ERROR|SHADER ERROR|Parse Error' "$L/plug_in.log" > "$L/bad.txt" && stop "a script does not load: $(first_line "$L/bad.txt")"
[ -f skyline/pack.bin ] && [ -f skyline/skyline.gd ] || stop "the skyline is not in the project"
native/build.sh > "$L/native.log" 2>&1 || stop "the desktop helper was not built: $(tail -1 "$L/native.log")"

# ---- export
say "2/5 exporting (a few minutes)"
"$G" --headless --path . --import > "$L/import.log" 2>&1 || stop "the import failed: $(tail -1 "$L/import.log")"
rm -rf "$B/stage" "$B/Project 992.zip"; mkdir -p "$B/stage"
"$G" --headless --path . --export-release macOS "$B/Project 992.zip" > "$L/export.log" 2>&1; code=$?
grep -E '^(SCRIPT |SHADER |USER )?ERROR' "$L/export.log" > "$L/bad.txt" && stop "the export: $(first_line "$L/bad.txt")"
[ $code = 0 ] && [ -s "$B/Project 992.zip" ] || stop "the export failed: $(tail -1 "$L/export.log")"
unzip -q "$B/Project 992.zip" -d "$B/stage" || stop "the exported file is broken"; rm -f "$B/Project 992.zip"
A="$B/stage/Project 992.app"; C="$A/Contents"
[ -x "$C/MacOS/Project 992" ] && ls "$C/Resources/"*.pck >/dev/null 2>&1 || stop "the export has no program or no data"
[ -f "$C/Frameworks/libp992.dylib" ] || stop "the desktop helper is not in the app"
grep -q LSUIElement "$C/Info.plist" || stop "the app would show an icon in the Dock"
"$PY" tools/pack_check.py pck "$C/Resources/"*.pck > "$L/pck.txt" 2>&1 || stop "$(tail -1 "$L/pck.txt")"

# ---- the city
if [ -z "${NO_WORLDS:-}" ]; then
  say "3/5 adding Miami"; mkdir -p "$C/Resources/worlds"
  "$PY" tools/pack_check.py plan "$R/cache/worlds" "$C/Resources/worlds" --local > "$L/city.txt" 2>&1 || stop "the city: $(grep error "$L/city.txt" | head -1 | cut -c1-200)"
  [ -f "$C/Resources/worlds/miami/world.json" ] || stop "the city was not copied"
fi

# ---- sign: adding files broke Godot's seal; ad hoc means without an Apple account
say "4/5 signing"
printf '<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">\n<plist version="1.0"><dict><key>com.apple.security.cs.disable-library-validation</key><true/></dict></plist>\n' > "$B/entitlements.plist"
if [ -n "$mac" ]; then
  codesign --force --sign - "$C/Frameworks/libp992.dylib" > "$L/sign.log" 2>&1 && codesign --force --sign - --entitlements "$B/entitlements.plist" "$A" >> "$L/sign.log" 2>&1 && codesign --verify --strict "$A" >> "$L/sign.log" 2>&1 || stop "signing failed: $(tail -1 "$L/sign.log")"
else
  RC=$(command -v rcodesign || echo /opt/rcodesign/bin/rcodesign); [ -x "$RC" ] || stop "rcodesign is missing: cargo install apple-codesign --locked --root /opt/rcodesign"
  "$RC" sign --entitlements-xml-file "$B/entitlements.plist" "$A" > "$L/sign.log" 2>&1 || stop "signing failed: $(tail -1 "$L/sign.log")"
fi
rm -rf "$B/Project 992.app"; mv "$A" "$B/Project 992.app" && rmdir "$B/stage"; A="$B/Project 992.app"
"$PY" tools/pack_check.py sizes "$A" > "$B/SIZES.txt"

# ---- the start
note=
if [ -n "$mac" ] && [ -n "$test" ]; then
  say "5/5 starting it for $secs seconds (it may come to the front; please leave the Mac alone)"
  J="$B/selftest.json"; rm -f "$J" "$B/selftest.jpg"
  caffeinate -d -u timeout $((secs + 420)) "$A/Contents/MacOS/Project 992" -- "--selftest=$J" "--seconds=$secs" > "$L/start.log" 2>&1; code=$?
  bash tools/read_start.sh "$L/start.log" "$J" $code > "$L/verdict.txt" || { cat "$L/verdict.txt"; exit 1; }
  note=$(cat "$L/verdict.txt")
elif [ -n "$mac" ]; then note="not started: --no-test"; else note="not started: this is not a Mac"; fi
if [ -n "$install" ] && [ -n "$mac" ]; then
  # Opened by hand or by its guard meanwhile: its files must not be changed under it (27 December: it read the new ones with the old places and crashed).
  pgrep -x "Project 992" >/dev/null 2>&1 && stop "Project 992 was opened while this ran: open it again, choose Quit, then start this script again"
  D=/Applications; [ -w "$D" ] || { D="$HOME/Applications"; mkdir -p "$D"; }
  rm -rf "$D/.Project 992.new"; cp -Rc "$A" "$D/.Project 992.new" 2>/dev/null || { rm -rf "$D/.Project 992.new"; cp -R "$A" "$D/.Project 992.new"; } || stop "copying to $D failed"
  rm -rf "$D/Project 992.app"; mv "$D/.Project 992.new" "$D/Project 992.app" && open "$D/Project 992.app" || stop "the installed app did not open"
  note="$note; installed in $D and started"
fi
echo "size $(du -shL "$A" | cut -f1 | tr -d ' '), $note"
fps=; [ -z "$mac" ] || [ -z "$test" ] || fps=" ($(echo "$note" | sed -n 's/.* s, \([0-9.]* pictures per second.*scale [0-9.]*)\), .*/\1/p'))"
echo "READY Runtime/app/build/Project 992.app$fps"
