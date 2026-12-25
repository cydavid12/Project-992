"""What may not stand in the guideway: the laser scan's tree finder took it for a row of trees, and rt/nature plants them again. Used by Runtime/worldgen/wg_nature.py."""
import json, os
import numpy as np
from scipy.spatial import cKDTree
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); DEPTH = {"mover": 1.35, "metrorail": 2.05}


def path(slug):
    """The layout made with the built city when there is one, else the one kept in git; None where there is no mover."""
    f = [f"{ROOT}/cache/mover/{slug}.json", f"{HERE}/godot/{slug}.json"]; f = [q for q in f if os.path.exists(q)]
    return max(f, key=os.path.getmtime) if f else None


def blocked(slug, xy, top):
    """True for each plant (x east, y north, height of its top above sea level) that would reach into the track: trunk within 2.6 m of a centre line, 1.2 m of a column."""
    out = np.zeros(len(xy), bool); f = path(slug)
    if not f or not len(xy): return out
    d = json.load(open(f)); by = {t["name"]: t for t in d["tracks"]}; Q = np.concatenate([np.c_[np.array(by[p["track"]]["line"])[p["a"]:p["b"] + 1], np.full(p["b"] - p["a"] + 1, DEPTH[by[p["track"]]["kind"]])] for p in d["pieces"]])
    r, i = cKDTree(Q[:, [0, 2]] * [1, -1]).query(xy, distance_upper_bound=2.6); k = np.isfinite(r); out[k] = np.asarray(top)[k] > Q[i[k], 1] - Q[i[k], 3] - .3
    feet = np.array([[c[1] + np.sin(c[5]) * u, -c[3] - np.cos(c[5]) * u] for c in d["columns"] for u in c[8]]); return out | (cKDTree(feet).query(xy)[0] < 1.2)
