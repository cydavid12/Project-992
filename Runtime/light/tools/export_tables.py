"""Writes the tables the Godot rig reads: p992_light/data/places.json, weather.json, stars.bin. Run again after World/season.py or sky.py change.
python3 Runtime/light/tools/export_tables.py [bsc5.dat.gz]   (Yale Bright Star Catalogue, 5th ed., http://tdc-www.harvard.edu/catalogs/bsc5.dat.gz)"""
import gzip, json, os, sys
import numpy as np
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))
sys.path.insert(0, ROOT + "/World")
import season, sky
OUT = ROOT + "/Runtime/light/p992_light/data"; os.makedirs(OUT, exist_ok=True)
SLUGS = "nocturne norway iceland swiss-alps amalfi elysium miami dubai new-york tokyo".split()
KEYS = "lat lon utc dst alt_m vis snow wind wind_from haze_tint cloud_tint albedo night_ev glow".split()
json.dump({s: {k: season.profile(s)[k] for k in KEYS} for s in SLUGS}, open(OUT + "/places.json", "w"), indent=0)
w = {}
for k, v in sky.WEATHER.items():
    low = [l for l in v["layers"] if l[0] != "cirrus"]; ci = [l for l in v["layers"] if l[0] == "cirrus"]
    l = low[0] if low else ("none", 1300, 2500, 0., .02, 1500)
    layered = {"cumulus": 0., "cumulus_congestus": .1, "stratocumulus": .55, "cumulonimbus": .75}.get(l[0], 1.) if low else 0.
    w[k] = dict(base=l[1], top=l[2], cover=l[3], ext=l[4], scale=l[5], layered=layered, ci_cover=ci[0][3] if ci else 0., ci_od=round(ci[0][4] * 800 * .55, 3) if ci else 0.,
                ci_scale=ci[0][5] if ci else 5200, direct=v["direct"], trans=v["trans"], vis_km=v["vis"], rain=v["rain"], snow=v["snow"], wind=v["wind"], dust=1. if k == "dust" else 0.)
w["mist"].update(base=700, top=1500, cover=.8, ext=.012, scale=1700, layered=.6, fog_h=90)   # the ground layer of mist is fog, not cloud
json.dump(dict(weather=w, alias=sky._ALIAS), open(OUT + "/weather.json", "w"), indent=0)
P = ROOT + "/Runtime/places/"
json.dump({d: json.load(open(P + d + "/light.json")) for d in sorted(os.listdir(P)) if os.path.exists(P + d + "/light.json")}, open(OUT + "/cities.json", "w"), indent=0)
if len(sys.argv) > 1:
    N = 128; G = np.zeros((N, N, 4), np.float32); n = 0
    for l in gzip.open(sys.argv[1], "rt", encoding="latin1"):
        try: ra = (int(l[75:77]) + int(l[77:79]) / 60 + float(l[79:83]) / 3600) * np.pi / 12; dec = (int(l[84:86]) + int(l[86:88]) / 60 + int(l[88:90]) / 3600) * np.pi / 180 * (-1 if l[83] == "-" else 1); m = float(l[102:107])
        except ValueError: continue
        bv = float(l[109:114] or 0) if l[109:114].strip() else .4
        d = np.array([np.cos(dec) * np.cos(ra), np.cos(dec) * np.sin(ra), np.sin(dec)]); q = d / np.abs(d).sum(); u = q[:2]
        if q[2] < 0: u = (1 - np.abs(q[1::-1])) * np.where(q[:2] >= 0, 1, -1)
        u = (u * .5 + .5) * N; i = np.minimum(u.astype(int), N - 1); f = 10 ** (-.4 * m)
        if f > G[i[1], i[0], 2]: G[i[1], i[0]] = (*(u - i), f, bv)
        n += 1
    G.astype(np.float16).tofile(OUT + "/stars.bin"); print(n, "stars read,", int((G[..., 2] > 0).sum()), "kept, one per cell")
