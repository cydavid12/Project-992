#!/bin/bash
# Captures of all region benches: regions.sh <out dir> [region...]
cd "$(dirname "$0")"; O=$1; shift; D=$(cd ../.. && pwd)/cache/streets/demo; declare -A C=([new-york]=0,14,1.5,0,-4,58 [tokyo]=-1.6,22,1.5,0,-5,58 [dubai]=2,14,1.5,0,-4,58); n=0
for r in ${@:-new-york tokyo dubai swiss-alps norway iceland amalfi}; do GLB=$D/$r.glb ./shot.sh $O/r_$r.png region=$r place=$D/${r}_place.json size=1000x562 "cam=${C[$r]:-1.5,6,1.5,-1,-5,58}" exposure=${E:-1.25} $X & n=$((n+1)); [ $((n%3)) = 0 ] && wait; done; wait
