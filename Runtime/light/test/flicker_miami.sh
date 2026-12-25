#!/bin/bash
# NOT RUN YET. The same 60 resting frames in the real app.  flicker_miami.sh APPCOPY NAME --time=2026-12-25T21:00:00 --weather=clear   (APPCOPY: app_shot.sh APPCOPY sync, after the Miami build)
# Logs the resident memory every 2 s to APPCOPY/NAME.rss (time, kB) and stops Godot at 13.5 GB.
here="$(cd "$(dirname "$0")" && pwd)"; c=$1; n=$2; shift 2; o="$c/flick"; mkdir -p "$o"; rm -f "$o/${n}"_[0-9]*.png; : > "$c/$n.rss"
grep -q capture_o "$c/core/capture.gd" || cp "$c/core/capture.gd" "$c/core/capture_o.gd"
sed 's#res://core/capture.gd#res://core/capture_o.gd#' "$here/motion_grab.gd" > "$c/core/capture.gd"
( P992_LIGHT=medium "$here/app_shot.sh" "$c" 1280x720 "$o/$n.png" 3000 --no-label --world=miami --at=3075,40 --preset=balanced --upscaler=fsr2 --scale=0.67 --step=0.0005 --frames=40 "$@" ) & a=$!
while kill -0 $a 2>/dev/null; do
  for p in $(pgrep -x godot); do tr '\0' ' ' < /proc/$p/cmdline | grep -qF -- "--shot=$o/$n.png" || continue
    r=$(awk '/VmRSS/{print $2}' /proc/$p/status); [ -n "$r" ] || continue; echo "$(date +%T) $r" >> "$c/$n.rss"; [ "$r" -gt 14155776 ] && { echo "STOPPED at $r kB"; kill $p; }; done
  sleep 2; done
echo "peak kB: $(sort -k2 -n "$c/$n.rss" | tail -n 1)"; python3 "$here/flicker.py" "$o/$n" "$o/${n}_map.png"
