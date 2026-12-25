#!/bin/bash
# The six Miami reference conditions on the reference street, two at a time. six.sh YARD OUTDIR [WxH] [quality] [only]
here="$(cd "$(dirname "$0")" && pwd)"; y=$1; o=$2; z=${3:-1280x720}; q=${4:-low}; mkdir -p "$o"
c=("0900 hour=9 weather=clear" "1300 hour=13 weather=broken" "1730 hour=17.2 weather=clear" "dusk hour=18.05 weather=broken" "night hour=20.5 weather=clear" "afterrain hour=19.5 weather=recent_rain wet=0.85 puddles=0.6" "feb1316 hour=13.267 date=2022-02-04 weather=clear")
for i in 0 2 4 6; do for k in $i $((i+1)); do [ -n "${c[$k]}" ] || continue; set -- ${c[$k]}; n=$1; shift; "$here/yard.sh" "$y" 280 out="$o/$n.png" size=$z q=$q "$@" & done; wait; done
