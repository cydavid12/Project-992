#!/bin/bash
# The whole pipeline for one place, from nothing to the packaged Mac app. Only what changed is done again.
#   Runtime/tech/build.sh miami [--list] [--only STEP,..] [--until STEP] [--force STEP,..] [--jobs 4] [--accept "reviewer"]        see API.md
set -euo pipefail; cd "$(dirname "$0")/../.."; R=$PWD
case " $* " in *" --list "*) ;; *) Runtime/tech/setup.sh;; esac
export VIRTUAL_ENV="$R/cache/tech/env" PATH="$R/cache/tech/env/bin:$R/cache/tech/bin:$PATH" PYTHONDONTWRITEBYTECODE=1 GODOT="${GODOT:-$(command -v godot || true)}" BLENDER="${BLENDER:-/opt/blender/blender}"
exec python3 Runtime/tech/build.py "$@"
