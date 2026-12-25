#!/bin/bash
# Parses every script and compiles nothing else: Runtime/nature/check.sh
cd "$(dirname "$0")/test"; timeout 60 godot --headless --path . --import >/dev/null 2>&1; for f in $(find -L nature -name '*.gd' ! -name city_view.gd ! -name approach.gd) view.gd bake.gd; do timeout 30 godot --headless --path . --check-only --script res://$f 2>&1 | grep -A1 -E 'SCRIPT ERROR' | sed "s|^|$f: |"; done; echo checked
