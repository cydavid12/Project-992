#!/bin/bash
# name x,z time
cd /home/user/project-992; timeout 270 Runtime/app/tools/play.sh 960x624 -- --world=miami --at=$2 --shot=/tmp/z_$1.png --time=2026-06-21T$3 --frames=8 --no-label > /tmp/z_$1.log 2>&1
echo "$1 $(grep -E 'P992 shot|SCRIPT ERROR|no road|SHADER' /tmp/z_$1.log | sort | uniq -c | head -4 | cut -c1-190)"
