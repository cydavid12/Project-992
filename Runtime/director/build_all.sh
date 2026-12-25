#!/bin/bash
# Every place from its source to cache/director/<place>.p9g and .ambient.json (about 10 minutes on 4 cores). Needs the extracts in cache/geo/_dl (README in API.md).
cd "$(dirname "$0")"; one() { p=$1; O=../../cache/director/$p
  if [ ! -f $O/net.xml ]; then case $p in iceland) python3 overture_roads.py $p;; nocturne|elysium) python3 invented.py $p;; *) python3 osm_prep.py $p;; esac; fi
  python3 build_graph.py $p && python3 ambient.py $p && python3 bays.py $p || return 1
  if python3 -c "import json,sys;sys.exit('$p' not in json.load(open('paths/points.json')))"; then python3 make_path.py $p || return 1; fi      # a place without a set path is not an error
  if [ $p = swiss-alps ]; then python3 make_path.py swiss-alps.winter; fi; }; export -f one
printf '%s\n' ${@:-new-york tokyo dubai miami amalfi miami-core norway swiss-alps iceland nocturne elysium} | xargs -P 3 -I{} bash -c 'one {}'
