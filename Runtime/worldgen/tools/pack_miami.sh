#!/bin/bash
# pack [region] [--mats] and show only real errors
cd /home/user/project-992
VK_ICD_FILENAMES=/usr/share/vulkan/icd.d/lvp_icd.json timeout 580 xvfb-run -a godot --audio-driver Dummy --path Runtime/app --script $PWD/Runtime/worldgen/godot/pack.gd -- miami $PWD/cache/worldgen user://worlds "$@" > /tmp/pack.log 2>&1
grep -v -i "leak\|~Dep\|at: cleanup" /tmp/pack.log | sort | uniq -c | sort -rn | head -${N:-14}
