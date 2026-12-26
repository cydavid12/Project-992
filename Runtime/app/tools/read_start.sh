#!/bin/bash
# Judges the self test of make_app_mac.sh:  read_start.sh <log> <selftest.json> <exit code>. Prints one line; "STOP ..." and 1 when it is not good.
# Script, shader and P992 errors stop. Other messages of the engine are only counted: some are harmless, and the log keeps them.
log=$1; json=$2; code=$3
say() { sed -n "s/^ *\"$1\": *\"\{0,1\}\([^\",]*\)\"\{0,1\},\{0,1\}\$/\1/p" "$json" 2>/dev/null | head -1; }
why=$(sed -n 's/^P992 selftest STOP //p' "$log" | head -1)
bad=$(grep -E 'SCRIPT ERROR|SHADER ERROR|Parse Error|P992 ERROR|Failed to load|No loader found|Cannot open file' "$log" | head -1 | cut -c1-200)
if [ "$code" = 124 ] || [ "$code" = 142 ]; then echo "STOP the app did not end by itself (log: Runtime/app/build/log/start.log)"; exit 1; fi
if [ "$code" -ge 128 ] 2>/dev/null; then echo "STOP the app crashed with signal $((code - 128)) (log: Runtime/app/build/log/start.log)"; exit 1; fi
[ -z "$why" ] || { echo "STOP $why"; exit 1; }
[ "$code" = 0 ] || { echo "STOP the app ended with code $code${bad:+: $bad}"; exit 1; }
[ -s "$json" ] || { echo "STOP the app wrote no result"; exit 1; }
[ -z "$bad" ] || { echo "STOP an error in the log: $bad"; exit 1; }
slow=; awk -v f="$(say fps)" 'BEGIN { exit !(f + 0 < 28) }' && slow=", SLOWER THAN THE GOAL OF 30"
n=$(grep -cE '^(USER )?ERROR' "$log"); echo "helper loaded, window at alpha $(say alpha), picture after $(say opened_after_s) s, $(say fps) pictures per second$slow (preset $(say preset), scale $(say scale)), $(say moved_m) m driven, $(say app_mb) MB, $n engine messages"
