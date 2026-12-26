#!/bin/bash
# Build the native helper. On a Mac with Apple's own clang (command line tools); on Linux arm64 macOS (cross, no Apple SDK) and Linux (for tests), which needs clang and lld.
set -euo pipefail; cd "$(dirname "$0")"; mkdir -p bin work; G=${GODOT:-godot}
[ -s work/gdextension_interface.h ] || (cd work && "$G" --headless --dump-gdextension-interface >/dev/null 2>&1) || true
[ -s work/gdextension_interface.h ] || { echo "Godot did not write gdextension_interface.h"; exit 1; }
F="-Wall -Wextra -Wno-unused-parameter -Wno-gnu-zero-variadic-macro-arguments -O2 -fvisibility=hidden -Iwork"
if [ "$(uname)" = Darwin ]; then
  clang -arch arm64 -mmacosx-version-min=13.0 $F -dynamiclib -install_name @rpath/libp992.dylib p992_native.c -o bin/libp992.dylib
else
  LD=$(command -v ld64.lld ld64.lld-18 ld64.lld-19 ld64.lld-20 2>/dev/null | head -1 || true); [ -n "$LD" ] || { apt-get install -y -qq lld >/dev/null; LD=$(ls /usr/bin/ld64.lld* | head -1); }
  cat > work/libSystem.tbd <<'T'
--- !tapi-tbd
tbd-version:     4
targets:         [ arm64-macos ]
install-name:    '/usr/lib/libSystem.B.dylib'
exports:
  - targets:     [ arm64-macos ]
    symbols:     [ _dlopen, _dlsym, dyld_stub_binder, _memset, _bzero, _memcpy, ___stack_chk_fail, ___stack_chk_guard ]
...
T
  clang -target arm64-apple-macos13.0 -ffreestanding $F -c p992_native.c -o work/mac.o
  "$LD" -arch arm64 -platform_version macos 13.0 14.0 -fixup_chains -dylib -install_name @rpath/libp992.dylib -o bin/libp992.dylib work/mac.o work/libSystem.tbd
  clang $F -shared -fPIC p992_native.c -o bin/libp992.so
fi
cat > bin/p992.gdextension <<'E'
[configuration]
entry_symbol = "p992_init"
compatibility_minimum = "4.8"
[libraries]
macos.arm64 = "res://native/bin/libp992.dylib"
linux.x86_64 = "res://native/bin/libp992.so"
E
ls -l bin
