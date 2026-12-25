#!/bin/bash
# Counts, not times, of the cloud map: rays, steps, texture reads. cloud_cost.sh COPY quality...   COPY = scratch folder with project.godot and light/ (yard.sh sync makes one). W="broken storm" picks the weathers.
here="$(cd "$(dirname "$0")" && pwd)"; cd "$1" || exit 1; shift; cp "$here/cloud_cost.gd" .; cp -r "$here/../p992_light/." light/
python3 - <<'P'
p='light/shaders/clouds.glsl';s=open(p).read()
s=s.replace('#include "atmo_common.glslinc"','int rd_=0, st_=0, li_=0;\n#define textureLod(a,b,c) (rd_++, textureLod(a,b,c))\n#include "atmo_common.glslinc"',1)
i=s.index('i < int(steps'); j=s.index('{',i); s=s[:j+1]+' st_++;'+s[j+1:]
i=s.index('float to_light('); j=s.index('{',i); s=s[:j+1]+' li_++;'+s[j+1:]
i=s.rindex('imageStore('); j=s.index(';',i); s=s[:i]+'imageStore(dst, px, vec4(rd_, st_, li_, 1.0))'+s[j:]
open(p,'w').write(s)
P
find .godot/imported -name '*.glsl-*' -delete; timeout 200 godot --headless --import 2>&1 | grep -iE "Parse Error|glsl.*error" | sort -u | head
for q in "$@"; do for w in ${W:-broken}; do timeout 300 xvfb-run -a godot --rendering-driver vulkan --audio-driver Dummy -s cloud_cost.gd -- q=$q weather=$w 2>&1 | grep -E "COST|SCRIPT ERROR"; done; done
echo "The shaders in this copy now draw counts: copy light/ again before taking pictures."
