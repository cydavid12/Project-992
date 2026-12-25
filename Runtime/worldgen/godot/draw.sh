#!/bin/bash
# Starts Godot so that it really draws, whatever the caller asked for: with --headless it saves instance positions and texture arrays empty, without an error.
a=(); for x in "$@"; do [ "$x" = --headless ] || a+=("$x"); done
[ "$(uname)" = Darwin ] && exec "${GODOT_BIN:-godot}" "${a[@]}"
export VK_ICD_FILENAMES=${VK_ICD_FILENAMES:-/usr/share/vulkan/icd.d/lvp_icd.json}
exec xvfb-run -a "${GODOT_BIN:-godot}" --audio-driver Dummy "${a[@]}"
