"""Take built scans of rt/scans into the street kit: python3 scans.py -> godot/streets/gen/scans/<id>.glb and gen/scans.json. Only ids below that exist in cache/scans/out are used.
turn = degrees that bring the object's front to local -Z (the side facing the road or the reader); for = the modelled assets it replaces near the road."""
import json, os, shutil
H = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(H, "..", "..", "cache", "scans", "out"); G = os.path.join(H, "godot", "streets", "gen"); os.makedirs(os.path.join(G, "scans"), exist_ok=True)
USE = json.load(open(os.path.join(H, "scans_use.json"))); d = {}
for i, q in USE.items():
    f = os.path.join(OUT, i, i + ".glb")
    if os.path.exists(f): shutil.copy(f, os.path.join(G, "scans", i + ".glb")); [shutil.copy(os.path.join(OUT, i, f"t_albedo{x}.png"), os.path.join(G, "scans", f"{i}_albedo{x}.png")) for x in ("", "_far")]; d[i] = q
json.dump(d, open(os.path.join(G, "scans.json"), "w")); print(len(d), "of", len(USE), "scans:", " ".join(d))
