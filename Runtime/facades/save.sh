#!/bin/bash
# Checkpoint of this track only: anything changed outside Runtime/facades (a local trial of another track's hook) is put back first.
set -euo pipefail; cd "$(dirname "$0")/../.."
git status --porcelain | awk '{print $2}' | grep -v '^Runtime/facades/' | grep -v "^Handoff/renders/runtime/facades" | grep -v "^Runtime/FEATURES.csv" | xargs -r git checkout -- 2>/dev/null || true
P992_COAUTHOR="Claude Fable 5.2" P992_SESSION_URL="https://claude.ai/code/session_01DqgjFYmhfi6w48DKRL6XwH" Tools/checkpoint.sh "$1"
