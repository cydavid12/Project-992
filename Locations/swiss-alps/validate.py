"""Assertions for the Swiss Alps pack (written alongside; run on demand: python3 validate.py)."""
import json, math, os
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
J = lambda n: json.load(open(os.path.join(HERE, n)))


def check_route():
    import route_gen as rg
    r = J("route.json"); segs = {s["id"]: s for s in r["segments"]}; P = {k: rg.solve(k) for k in segs}
    for a in segs.values():
        p = P[a["id"]]
        for b in a["allowed_successors"]:
            q = P[b]
            assert max(abs(p[c][-1] - q[c][0]) for c in "xyz") < 1e-6, (a["id"], b, "position")
            assert abs(math.sin(p["heading"][-1] - q["heading"][0])) < 1e-6 and math.cos(p["heading"][-1] - q["heading"][0]) > 0
            for c in ("grade", "kappa", "bank", "v", "wl", "wr"):
                assert abs(p[c][-1] - q[c][0]) < 1e-6, (a["id"], b, c)
        assert a["max_abs_grade"] <= 0.095, (a["id"], a["max_abs_grade"])
        assert a["min_radius_centreline_m"] >= 15.9
        # tangent really is the derivative of position
        d = np.hypot(np.diff(p["x"]), np.diff(p["y"]))
        assert abs(d - p["s"][1]).max() < 0.02, a["id"]
        h = np.arctan2(np.diff(p["x"]), np.diff(p["y"])); hm = (p["heading"][1:] + p["heading"][:-1]) / 2
        assert np.abs(np.sin(h - hm)).max() < 0.01, a["id"]
        assert (np.abs(np.diff(p["v"]**2)) / 2 / p["s"][1]).max() < 2.05
        # rear axle stays inside its lane through the hairpin, body envelope 1.90 m
        e = rg.ego_track(p); ov = np.abs(rg.WHEELBASE**2 * e["kappa"] / 2)
        assert (ov + 0.95 < p["wr"] / 2).all(), a["id"]
    # corridors: no at-grade crossing or near miss except around shared nodes
    names = list(P)
    for i, a in enumerate(names):
        for b in names[i:]:
            p, q = P[a], P[b]; ia = np.arange(0, len(p["s"]), 5); ib = np.arange(0, len(q["s"]), 5)
            D = np.hypot(p["x"][ia][:, None] - q["x"][ib], p["y"][ia][:, None] - q["y"][ib])
            if a == b:
                D[np.abs(p["s"][ia][:, None] - q["s"][ib]) < 90] = 1e9
            for n in {rg.SEGS[a]["frm"], rg.SEGS[a]["to"]} & {rg.SEGS[b]["frm"], rg.SEGS[b]["to"]}:
                c = rg.NODES[n]; near = np.hypot(p["x"][ia] - c[0], p["y"][ia] - c[1]) < 330
                nb = np.hypot(q["x"][ib] - c[0], q["y"][ib] - c[1]) < 330
                D[np.ix_(near, nb)] = 1e9
            assert D.min() > 18, (a, b, D.min(), np.unravel_index(D.argmin(), D.shape))
    return segs


def check_world():
    """Cross-check against w23's road module once it is present."""
    import sys; sys.path.insert(0, os.path.join(HERE, "..", "..", "World"))
    import road, route_gen as rg
    for s in J("route.json")["segments"]:
        surf = road.Surface(road.load_segment(os.path.join(HERE, "route.json"), s["id"])); p = rg.solve(s["id"])
        q = np.linspace(0, 1, 600); f = surf.frame(q*surf.length)["pos"]
        err = max(np.abs(np.interp(q*p["s"][-1], p["s"], p[c]) - np.asarray(f)[..., i]).max() for i, c in enumerate("xyz"))
        print(s["id"], "spline error %.3f m" % err, road.validate(surf))


def check_pack(segs):
    loc, ev = J("location.json"), J("events.json")
    for n in ("lighting.json", "audio.json", "sources.json"): J(n)
    assert sum(w["weight"] for w in loc["weather"]) == 100
    assert loc["fallback_segment"] in segs and {s["id"] for s in loc["segments"]} == set(segs)
    for s in loc["segments"]:
        assert s["allowed_successors"] == segs[s["id"]]["allowed_successors"]
    # everything reachable, and the exit is reachable from everywhere
    for start in segs:
        seen, todo = set(), [start]
        while todo:
            k = todo.pop()
            if k in seen or k not in segs: continue
            seen.add(k); todo += segs[k]["allowed_successors"]
        assert "x1-southbound-tunnel" in seen
    it = loc["reference_itinerary"]; t = 0
    for a, b in zip(it["visits"], it["visits"][1:]):
        assert b["segment"] in segs[a["segment"]]["allowed_successors"]
    for v in it["visits"]:
        assert abs(v["start_s"] - t) < 0.05; t = v["start_s"] + v["duration_s"]
    assert abs(t - 8640) < 0.5
    ids = {e["id"] for e in ev["events"]}
    assert len(ids) == len(ev["events"])
    for e in ev["events"]:
        lo, hi = e["duration_s"]; assert 0 < lo <= hi and e["cooldown_s"] >= 0
        assert e["fallback"] in ids | {"omit"}, e["id"]
        for a in e["anchors"]:
            s = segs[a["segment"]]; x, y = a["window_s"]; assert 0 <= x < y <= s["length_m"], (e["id"], a)
    r = [e for e in ev["events"] if e["class"] == "rare"]; assert [e["chance"] for e in r] == [0.04]
    sig = loc["signature_inspection"]; t0 = sig["slot_offset_s"]
    v = [v for v in it["visits"] if v["start_s"] <= t0 < v["start_s"] + v["duration_s"]][0]
    assert v["segment"] in [a["segment"] for a in r[0]["anchors"]]


def check_snow():
    import snow_state as ss
    s = ss.SnowState(); s.run(ss.PRESETS["light_snow"], 14, 600)
    a = s.as_dict(); s.run(ss.PRESETS["tunnel"], 19.5, 35); b = s.as_dict()
    assert all(b[k] > 0.85 * a[k] > 0.05 for k in ("arch_front", "arch_rear", "lower_bumper", "behind_rear_wheels")), (a, b)
    assert s.deposit_rate(ss.PRESETS["tunnel"], 19.5)["arch_front"] == 0
    assert not any(ss.in_exhaust_exclusion(p) for z in ss.ZONES.values() for p in z["anchors"])
    x = ss.TrackRefill(); x.run(0.6, 900); assert 0.2 < x.exposed < 0.9


if __name__ == "__main__":
    segs = check_route(); print("route ok"); check_snow(); print("snow ok"); check_pack(segs); print("pack ok")
