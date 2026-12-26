#!/usr/bin/env python3
"""Mid-Beach (km 25.3 to 29.8) from the REAL outlines of the district, without the finished city: only the houses of places/collins.py are built, into cache/facades/midbeach.
Needs cache/worldgen/miami/{buildings,network}.json.   python3 Runtime/facades/bench/real.py [id-prefix ...]   prints families, triangles; writes cache/facades/midbeach.json (what worldgen must leave out)"""
import collections, json, os, sys, types
HERE = os.path.dirname(os.path.abspath(__file__)); F = os.path.dirname(HERE); ROOT = os.path.dirname(os.path.dirname(F)); sys.path.insert(0, F)
import build
from places import collins, miami, downtown

W = ROOT + "/cache/worldgen"; os.makedirs(W + "/midbeach", exist_ok=True)
for f in ("buildings.json", "network.json"):
    if not os.path.lexists(W + "/midbeach/" + f): os.symlink("../miami/" + f, W + "/midbeach/" + f)
mod = types.ModuleType("places.midbeach"); mod.BUILDINGS = {}; mod.STREET = "Collins Avenue"; mod.rows_load, mod.rows_save = downtown.rows_load, downtown.rows_save
def auto(B, street_of, taken):
    s = collins.auto(B, street_of, set(miami.BUILDINGS)); s.update(collins.behind(B, set(miami.BUILDINGS) | set(s))); print(collections.Counter((q.get("street", "far"), q.get("base", q.get("family")), q.get("face", "")) for q in s.values())); return s
mod.auto = auto; sys.modules["places.midbeach"] = mod; sys.argv = ["build.py", "midbeach"] + sys.argv[1:]; build.main()
os.replace(F + "/replace_midbeach.json", ROOT + "/cache/facades/midbeach.json")
