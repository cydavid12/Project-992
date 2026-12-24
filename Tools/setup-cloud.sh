#!/usr/bin/env bash
# Project 992 cloud workspace setup (Linux). Installs a pinned official Swift toolchain to /opt/swift.
# Repeatable: exits early when the pinned version is already present. Needs no Mac SDK, account or paid service.
set -euo pipefail

SWIFT_VERSION="6.4.4"
SWIFT_SHA256="d43c5cd756284117b617ffc7a2bfa262073c2777eb13c26ef5f2fc68b6e28ef6"
SWIFT_SIGNING_FPR="52BB7E3DE28A71BE22EC05FFEF80A866B47A981F"
SWIFT_HOME="${SWIFT_HOME:-/opt/swift}"

[ "$(uname -s)" = Linux ] || { echo "setup-cloud: Linux only. On the Mac use the installed Xcode toolchain." >&2; exit 2; }
. /etc/os-release
if [ "${ID}-${VERSION_ID}" != "ubuntu-24.04" ] || [ "$(uname -m)" != x86_64 ]; then
  echo "setup-cloud: pinned toolchain is for ubuntu-24.04 x86_64, found ${ID}-${VERSION_ID} $(uname -m)" >&2; exit 2
fi

check_tools() {
  echo "swift:   $("$SWIFT_HOME/usr/bin/swift" --version 2>/dev/null | head -1 || echo missing)"
  echo "python3: $(python3 --version 2>/dev/null || echo missing)"
  local ff blender=/opt/blender/blender
  ff="$(command -v ffmpeg || true)"; echo "ffmpeg:  ${ff:-missing}"
  [ -x "$blender" ] && echo "blender: $blender" || echo "blender: missing"
}

if [ -x "$SWIFT_HOME/usr/bin/swift" ] && "$SWIFT_HOME/usr/bin/swift" --version 2>/dev/null | grep -q "Swift version ${SWIFT_VERSION} "; then
  check_tools; exit 0
fi
[ -e "$SWIFT_HOME" ] && { echo "setup-cloud: $SWIFT_HOME exists with a different toolchain; move it first" >&2; exit 3; }

FREE_KB="$(df --output=avail "$(dirname "$SWIFT_HOME")" | tail -1)"
[ "$FREE_KB" -gt 7000000 ] || { echo "setup-cloud: need 7 GB free" >&2; exit 4; }

NAME="swift-${SWIFT_VERSION}-RELEASE-ubuntu24.04"
BASE="https://download.swift.org/swift-${SWIFT_VERSION}-release/ubuntu2404/swift-${SWIFT_VERSION}-RELEASE"
WORK="$(mktemp -d)"; trap 'rm -rf "$WORK"' EXIT
ARCHIVE="${P992_SWIFT_ARCHIVE:-$WORK/$NAME.tar.gz}"
[ -f "$ARCHIVE" ] || curl -fL --retry 3 -sS -o "$ARCHIVE" "$BASE/$NAME.tar.gz"
curl -fL --retry 3 -sS -o "$WORK/swift.sig" "$BASE/$NAME.tar.gz.sig"
curl -fL --compressed --retry 3 -sS -o "$WORK/keys.asc" "https://www.swift.org/keys/all-keys.asc"

echo "$SWIFT_SHA256  $ARCHIVE" | sha256sum -c -
export GNUPGHOME="$WORK/gnupg"; mkdir -m 700 "$GNUPGHOME"
gpg --batch --quiet --import "$WORK/keys.asc"
gpg --batch --status-fd 1 --verify "$WORK/swift.sig" "$ARCHIVE" 2>/dev/null > "$WORK/status" || true
grep -q "^\[GNUPG:\] VALIDSIG .*${SWIFT_SIGNING_FPR}\$" "$WORK/status" || { echo "setup-cloud: signature check failed" >&2; exit 5; }

mkdir -p "$SWIFT_HOME"
tar xzf "$ARCHIVE" -C "$SWIFT_HOME" --strip-components=1 --no-same-owner
check_tools
echo "Add to PATH: export PATH=$SWIFT_HOME/usr/bin:\$PATH"

# Used by Tools/compare.py
python3 -m pip install -q numpy scipy pillow opencv-python-headless
