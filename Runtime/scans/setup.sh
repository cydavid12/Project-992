#!/bin/bash
# Tools for the scan pipeline (all free). Usage: setup.sh NODE_DIR
set -euo pipefail; N=$1
[ -x "${BLENDER:-/opt/blender/blender}" ] || { mkdir -p /opt/blender; curl -fsSL https://download.blender.org/release/Blender5.1/blender-5.1.2-linux-x64.tar.xz | tar xJ -C /opt/blender --strip-components=1; }
[ -x /opt/scanpy/bin/python ] || python3 -m venv /opt/scanpy
/opt/scanpy/bin/pip -q install numpy scipy pillow trimesh xatlas coacd meshoptimizer
mkdir -p "$N"; [ -f "$N/package.json" ] || echo '{"private":true}' > "$N/package.json"
npm i --silent --prefix "$N" ktx2-encoder@0.6.0 sharp@0.34 @gltf-transform/core@4 @gltf-transform/extensions@4 @gltf-transform/functions@4
