#!/bin/bash
# Tools for the whole pipeline on Linux x86-64, pinned: Godot, export templates, Blender, Python packages. Repeatable; does nothing when all is there.
#   setup.sh [--relock]     --relock writes deps.lock again after a change in requirements.in (needs uv)
# Python lives in cache/tech/env (never the system's); cache/tech/bin holds `python3`, `pip` and `gdr` (Godot on the software rasteriser). build.sh puts both first in PATH.
set -euo pipefail; cd "$(dirname "$0")"; R=$(cd ../.. && pwd); E=$R/cache/tech/env; B=$R/cache/tech/bin; mkdir -p "$B"
if [ "${1:-}" = --relock ]; then
  uv pip compile -q --generate-hashes --python-version 3.13 --python-platform x86_64-unknown-linux-gnu requirements.in -o deps.lock; echo "deps.lock written"; exit; fi
apt=(); for c in osmium:osmium-tool rsync:rsync zip:zip unzip:unzip xvfb-run:xvfb; do command -v ${c%%:*} >/dev/null || apt+=(${c##*:}); done
[ ${#apt[@]} = 0 ] || { apt-get update -qq || true; DEBIAN_FRONTEND=noninteractive apt-get install -y -qq "${apt[@]}" >/dev/null; }
t=~/.local/share/godot/export_templates/4.8.stable/macos.zip
if ! command -v godot >/dev/null || [ ! -f $t ] || [ ! -f /usr/share/vulkan/icd.d/lvp_icd.json ]; then "$R/Runtime/app/tools/setup_linux.sh" --templates; fi
BL=${BLENDER:-/opt/blender/blender}
if [ ! -x "$BL" ]; then
  S=aaccb355f50183979b698bcce7467103a76261b5fa59f4972295842662a285fb; f=$R/cache/tech/blender-5.1.2-linux-x64.tar.xz    # from download.blender.org/release/Blender5.1/blender-5.1.2.sha256
  [ -f "$f" ] || curl -fsSL -o "$f" https://download.blender.org/release/Blender5.1/blender-5.1.2-linux-x64.tar.xz
  echo "$S  $f" | sha256sum -c - >/dev/null || { rm -f "$f"; echo "checksum mismatch: Blender"; exit 1; }
  mkdir -p /opt/blender; tar xJf "$f" -C /opt/blender --strip-components=1; rm -f "$f"; fi
k=$(sha256sum deps.lock | cut -c1-16)
if [ "$(cat "$E/lock" 2>/dev/null)" != "$k" ]; then
  if command -v uv >/dev/null; then uv venv -q --allow-existing "$E"; uv pip install -q --python "$E/bin/python" --require-hashes -r deps.lock
  else python3 -m venv "$E"; "$E/bin/pip" -q install --require-hashes -r deps.lock; fi
  echo "$k" > "$E/lock"; fi
cat > "$B/gdr" <<'G'
#!/bin/bash
# Godot with a real renderer but no screen and no GPU (Mesa lavapipe under Xvfb)
export VK_ICD_FILENAMES=${VK_ICD_FILENAMES:-/usr/share/vulkan/icd.d/lvp_icd.json}
exec xvfb-run -a -s "-screen 0 1920x1200x24" godot --audio-driver Dummy "$@"
G
chmod +x "$B/gdr"; echo "tools ready"
