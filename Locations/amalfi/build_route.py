"""Deterministic generator for route.json (Amalfi pack). Run: python3 build_route.py  (needs numpy only).

Frame: pack-local metres, Z up, origin = road centreline at the Alps tunnel join, +Y = travel direction there.
Curvature > 0 bends left. bank_rad > 0 raises the right-hand edge (correct superelevation for a left bend).
Each segment is authored as straights and arcs, smoothed into easements, integrated, and closed onto
shared nodes by a small least-norm solve, so joins match in position, tangent, curvature (0) and grade.
"""
import json, math, os
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
DS = 0.25          # integration step
STEP = 8.0         # nominal control point spacing
EASE = 22.0        # easement (transition) length
SEA_Z = -92.0
G = 9.81
A_LAT, A_ACC, A_BRK = 2.3, 1.1, 1.3   # calm driving

S = lambda L: ("S", float(L), 0.0)
T = lambda R, deg: ("T", float(R), float(deg))     # deg > 0 = left

# id: start node, end node, plan, vertical knots [(fraction, z)], end grade, limit m/s, meta
SEGS = {
 "s00_alps_join_tunnel": dict(a="N0", b="N1", close=False, limit=19.44, end_speed=13.9,
    plan=[S(80), T(420, 9), S(50), T(420, -9), S(80)], z=[], z1=-9.6, g1=-0.015, district="entry", group="entry", zone="tunnel_limestone"),
 "a1_first_light_bend": dict(a="N1", b="N2", limit=13.9, district="A", group="coast",
    plan=[S(150), S(30), T(75, 62), S(45), T(48, -84), S(55), T(110, 48), S(70), T(60, -58), S(40), T(85, 50), S(60)],
    z=[(.45, -20)], z1=-24.0, g1=-0.012, zone="cliff_open"),
 "a2_cove_cliffs": dict(a="N2", b="N3", limit=13.9, district="A", group="coast",
    plan=[S(50), T(65, 26), S(40), T(38, -80), S(75), T(90, 70), S(110), T(70, -66), S(40), T(55, 74), S(70), T(40, -98), S(60), T(120, 52), S(80)],
    z=[(.3, -18), (.65, -27)], z1=-30.0, g1=-0.02, zone="cliff_open"),
 "a2_alt_old_gallery": dict(a="N2", b="N3", close=True, limit=11.1, district="A", group="coast_alt",
    plan=[S(50), T(60, 62), S(150), T(85, -64), S(190), T(140, -20), S(200), T(150, 26), S(150), T(80, -72), S(140), T(60, 60), S(70)],
    z=[(.35, -6), (.6, -6)], z1=-30.0, g1=-0.02, zone="gallery_open_arches"),
 "b1_village_street": dict(a="N3", b="N4", limit=8.33, district="B", group="village",
    plan=[S(45), T(45, -38), S(70), T(30, 78), S(60), T(24, -92), S(85), T(34, 88), S(55), T(28, -96), S(80), T(40, 62), S(65), T(60, -34), S(60), T(70, 32), S(50)],
    z=[(.35, -42), (.7, -47)], z1=-46.0, g1=0.0, zone="village_narrow"),
 "b2_above_the_roofs": dict(a="N3", b="N4", close=True, limit=11.1, district="B", group="village_alt",
    plan=[S(45), T(70, 58), S(130), T(42, -96), S(120), T(85, 52), S(160), T(75, -62), S(110), T(48, 40), S(90), T(65, -52), S(60), T(80, 60), S(50)],
    z=[(.3, -17), (.5, -17)], z1=-46.0, g1=0.0, zone="village_above"),
 "c1_parapet_run": dict(a="N4", b="N5", limit=13.9, district="C", group="coast",
    plan=[S(60), T(80, 44), S(90), T(46, -96), S(85), T(130, 56), S(150), T(60, -62), S(50), T(70, 78), S(80), T(42, -88), S(70), T(95, 68), S(70)],
    z=[(.35, -33), (.7, -40)], z1=-36.0, g1=0.012, zone="cliff_open"),
 "c1_alt_chapel_cut": dict(a="N4", b="N5", close=True, limit=11.1, district="C", group="coast_alt",
    plan=[S(50), T(60, 72), S(190), T(80, -70), S(210), T(140, -26), S(220), T(150, 26), S(150), T(80, -74), S(170), T(60, 74), S(70)],
    z=[(.35, -17), (.62, -15)], z1=-36.0, g1=0.012, zone="cliff_open"),
 "c2_high_arched_bridge": dict(a="N5", b="N6", limit=13.9, district="C", group="coast",
    plan=[S(40), T(80, 30), S(40), T(90, -30), S(270), T(110, 16), S(50), T(110, -16), S(50)],
    z=[(.4, -31.5), (.65, -28)], z1=-25.0, g1=0.02, zone="bridge"),
 "c3_ravine_climb": dict(a="N6", b="N7", limit=16.67, district="C", group="departure",
    plan=[S(50), T(90, -34), S(110), T(100, 62), S(140), T(62, -60), S(90), T(85, 74), S(150), T(70, -52), S(100), T(130, 36), S(120), T(110, -26), S(80)],
    z=[(.3, 1), (.65, 38)], z1=70.0, g1=0.05, zone="ravine"),
 "d1_deepening_arches": dict(a="N7", b="N8", limit=16.67, district="departure", group="departure",
    plan=[S(70), T(180, 28), S(130), T(160, -34), S(140), T(220, 24), S(150), T(260, -18), S(90)],
    z=[(.5, 88)], z1=101.0, g1=0.02, zone="arches"),
 "x1_natural_rock_tunnel": dict(a="N8", b="N9", limit=16.67, end_speed=14.0, district="exit", group="departure",
    plan=[S(70), T(320, 10), S(80), T(320, -10), S(110)], z=[(.6, 104.2)], z1=105.0, g1=0.0, zone="tunnel_natural"),
 "r1_lemon_terraces": dict(a="N6", b="N10", limit=11.1, district="A", group="inland_return",
    plan=[S(50), T(45, 84), S(150), T(90, -40), S(160), T(60, 70), S(190), T(75, 62), S(210), T(85, -44), S(230), T(70, 52), S(240),
          T(95, -36), S(260), T(110, 40), S(240), T(90, -34), S(220), T(120, 28), S(160)],
    z=[(.2, 6), (.5, 28), (.8, 30)], z1=20.0, g1=-0.02, zone="valley"),
 "r2_inland_tunnel": dict(a="N10", b="N1", close=True, limit=13.9, district="A", group="inland_return",
    plan=[S(120), T(260, 20), S(500), T(240, -18), S(500), T(150, 80), S(120), T(140, 75), S(120)],
    z=[(.3, 13), (.7, 0)], z1=-9.6, g1=-0.015, zone="tunnel_inland"),
}
ORDER = list(SEGS)
SUCC = {k: [j for j in ORDER if SEGS[j]["a"] == SEGS[k]["b"]] for k in ORDER}
START = {"N0": (np.array([0., 0., 0.]), 0.0, -0.03, 19.5)}     # pos, heading, grade, speed


def kappa_profile(plan):
    cum, vals = [0.0], []
    for kind, a, b in plan:
        L = a if kind == "S" else a * abs(math.radians(b))
        cum.append(cum[-1] + L)
        vals.append(0.0 if kind == "S" else math.copysign(1 / a, b))
    n = max(8, int(round(cum[-1] / DS)))
    L = cum[-1]; ds = L / n
    s = (np.arange(n) + .5) * ds
    # exact cell averages keep the integral differentiable for the closure solve
    I = np.interp(np.arange(n + 1) * ds, cum, np.concatenate([[0], np.cumsum(np.diff(cum) * vals)]))
    k = np.diff(I) / ds
    m = int(round(EASE / ds)) | 1
    w = np.hanning(m + 2)[1:-1]; w /= w.sum()
    k = np.convolve(np.pad(k, m // 2), w, "valid")
    return s, k, ds, L


def integrate(plan, pos, psi):
    s, k, ds, L = kappa_profile(plan)
    h = psi + np.concatenate([[0], np.cumsum(k) * ds])
    hm = .5 * (h[1:] + h[:-1])
    x = pos[0] + np.concatenate([[0], np.cumsum(-np.sin(hm)) * ds])
    y = pos[1] + np.concatenate([[0], np.cumsum(np.cos(hm)) * ds])
    return x, y, h, np.concatenate([[0], .5 * (k[1:] + k[:-1]), [0]]), ds, L


def close(plan, pos, psi, tgt, tpsi):
    """Least-norm change of interior lengths and turn angles so the path ends exactly on the node."""
    idx, scale, lo = [], [], []
    for i, (kind, a, b) in enumerate(plan):
        if kind == "S" and 0 < i < len(plan) - 1:
            idx.append((i, 1)); scale.append(a)
        elif kind == "T":
            idx.append((i, 2)); scale.append(18.0)
    p0 = np.array([plan[i][j] for i, j in idx]); scale = np.array(scale); q = np.zeros(len(idx))

    def mk(q):
        pl = [list(e) for e in plan]
        for (i, j), v in zip(idx, p0 + q * scale):
            pl[i][j] = v
        return [tuple(e) for e in pl]

    def res(q):
        x, y, h, *_ = integrate(mk(q), pos, psi)
        return np.array([x[-1] - tgt[0], y[-1] - tgt[1], (h[-1] - tpsi) * 300])
    r = res(q)
    for _ in range(60):
        if np.abs(r).max() < 1e-9:
            break
        J = np.array([(res(q + np.eye(len(q))[i] * 1e-5) - r) / 1e-5 for i in range(len(q))]).T
        st = -np.linalg.pinv(J) @ r
        f = 1.0
        while f > 1e-3:
            r2 = res(q + f * st)
            if np.linalg.norm(r2) < np.linalg.norm(r):
                break
            f *= .5
        q = q + f * st; r = r2
    pl = mk(q)
    assert np.abs(r).max() < 1e-6, ("closure failed", r)
    assert all(e[1] > 18 for e in pl), ("closure made a segment too short", pl)
    return pl, float(np.abs(q).max())


def vertical(sL, z0, g0, knots, z1, g1):
    """Cubic Hermite through knots; interior slopes from neighbours, end slopes exact."""
    L = sL[-1]
    ks = np.array([0] + [f * L for f, _ in knots] + [L]); kz = np.array([z0] + [z for _, z in knots] + [z1])
    m = np.zeros(len(ks)); m[0], m[-1] = g0, g1
    d = np.diff(kz) / np.diff(ks)
    for i in range(1, len(ks) - 1):
        m[i] = 0 if d[i - 1] * d[i] <= 0 else 2 * d[i - 1] * d[i] / (d[i - 1] + d[i])
    i = np.clip(np.searchsorted(ks, sL, "right") - 1, 0, len(ks) - 2)
    h = ks[i + 1] - ks[i]; t = (sL - ks[i]) / h
    z = (2*t**3-3*t**2+1)*kz[i] + (t**3-2*t**2+t)*h*m[i] + (-2*t**3+3*t**2)*kz[i+1] + (t**3-t**2)*h*m[i+1]
    g = ((6*t**2-6*t)*(kz[i]-kz[i+1]))/h + (3*t**2-4*t+1)*m[i] + (3*t**2-2*t)*m[i+1]
    return z, g


NODE_SPEED = {"N1": 13.9, "N2": 12.5, "N3": 8.33, "N4": 9.5, "N5": 13.0, "N6": 11.0, "N7": 15.0, "N8": 15.0, "N9": 14.0, "N10": 11.1}


def solve():
    nodes = dict(START); out = {}
    for sid in ORDER:
        c = SEGS[sid]; pos, psi, g0, v0 = nodes[c["a"]]
        plan, dev = c["plan"], 0.0
        if c.get("close"):
            tp = nodes[c["b"]][1]
            free = integrate(plan, pos, psi)[2][-1]
            tp = tp + 2 * math.pi * round((free - tp) / (2 * math.pi))
            plan, dev = close(plan, pos, psi, nodes[c["b"]][0], tp)
        x, y, h, k, ds, L = integrate(plan, pos, psi)
        sL = np.arange(len(x)) * ds
        z, g = vertical(sL, pos[2], g0, c["z"], c["z1"], c["g1"])
        end = np.array([x[-1], y[-1], z[-1]]); v1 = NODE_SPEED[c["b"]]
        if c["b"] not in nodes:
            nodes[c["b"]] = (end, float(h[-1]), c["g1"], v1)
        vmax = np.minimum(c["limit"], np.sqrt(A_LAT / np.maximum(np.abs(k), 1e-5)))
        vmax[0] = min(vmax[0], v0) if sid != "s00_alps_join_tunnel" else v0
        vmax[-1] = min(vmax[-1], v1)
        if sid == "s00_alps_join_tunnel":
            vmax[:] = 19.5; vmax[-1] = v1
        v = vmax.copy()
        for i in range(1, len(v)): v[i] = min(v[i], math.sqrt(v[i-1]**2 + 2*A_ACC*ds))
        for i in range(len(v) - 2, -1, -1): v[i] = min(v[i], math.sqrt(v[i+1]**2 + 2*A_BRK*ds))
        out[sid] = dict(x=x, y=y, z=z, h=h, k=k, g=g, v=v, s=sL, L=L, plan=plan, dev=dev)
    return nodes, out


def bank_of(k, v):
    return np.clip(0.45 * v * v * k / G, -0.055, 0.055)


def widths(sid, s, L):
    """lane width, shoulder. Joins keep the neighbour's 3.5 m; the coast road is 3.25 m."""
    lane = np.full_like(s, 3.25); sh = np.full_like(s, 0.35)
    if sid == "s00_alps_join_tunnel":
        t = np.clip((s - 120) / (L - 180), 0, 1); t = t*t*(3-2*t); lane = 3.5 - .25*t; sh = .8 - .45*t
    if sid == "x1_natural_rock_tunnel":
        t = np.clip((s - 40) / (L - 160), 0, 1); t = t*t*(3-2*t); lane = 3.25 + .25*t; sh = .35 + .40*t
    return lane, sh


def feature_spans(sid, L):
    """Structures by distance along the segment: used by the recipe, audio zones, wet patches and event occluders."""
    f = lambda kind, a, b, **k: dict(kind=kind, s0=round(a, 1), s1=round(b, 1), **k)
    return {
     "s00_alps_join_tunnel": [f("tunnel", 0, L, lining="rough_limestone", clear_width=9.6, crown=6.2)],
     "a1_first_light_bend": [f("tunnel", 0, 150, lining="rough_limestone", clear_width=9.0, crown=6.0), f("parapet", 152, L, side="right"),
                             f("rock_wall", 152, L, side="left"), f("rock_arch", .62*L, .62*L + 9, clear_width=9.0, crown=5.6)],
     "a2_cove_cliffs": [f("parapet", 0, L, side="right"), f("rock_wall", 0, .86*L, side="left"), f("rock_arch", .30*L, .30*L + 14, clear_width=9.0, crown=5.6),
                        f("lemon_terrace", .45*L, .62*L, side="left"), f("villa_group", .86*L, L, side="left")],
     "a2_alt_old_gallery": [f("rock_wall", 0, .30*L, side="left"), f("parapet", 0, .30*L, side="right"),
                            f("gallery", .32*L, .58*L, side="right", opening=4.2, pier=1.6, clear_width=8.6, crown=5.6), f("parapet", .60*L, L, side="right"), f("rock_wall", .60*L, L, side="left")],
     "b1_village_street": [f("houses", .06*L, .94*L, side="both", setback=[1.4, 3.2]), f("shopfronts", .34*L, .56*L, side="left"),
                           f("linen_shades", .36*L, .54*L, side="left"), f("house_arch", .44*L, .44*L + 11, clear_width=8.6, crown=5.2),
                           f("piazza", .56*L, .62*L, side="right"), f("side_street", .30*L, .30*L + 6, side="left"), f("side_street", .70*L, .70*L + 6, side="left")],
     "b2_above_the_roofs": [f("parapet", 0, L, side="right"), f("rock_wall", 0, L, side="left"), f("bougainvillea", .22*L, .40*L, side="left"),
                            f("rock_arch", .72*L, .72*L + 12, clear_width=9.0, crown=5.6)],
     "c1_parapet_run": [f("parapet", 0, L, side="right"), f("rock_wall", .10*L, L, side="left"), f("villa_group", 0, .10*L, side="left"),
                        f("rock_arch", .55*L, .55*L + 18, clear_width=9.0, crown=5.6)],
     "c1_alt_chapel_cut": [f("parapet", 0, .34*L, side="right"), f("rock_wall", 0, .34*L, side="left"), f("tunnel", .36*L, .56*L, lining="rough_limestone", clear_width=8.8, crown=5.8),
                           f("chapel", .62*L, .62*L + 20, side="left"), f("parapet", .58*L, L, side="right"), f("rock_wall", .68*L, L, side="left")],
     "c2_high_arched_bridge": [f("parapet", 0, L, side="right"), f("bridge", 190, 390, main_span=96.0, side_arches=8, width=8.6)],
     "c3_ravine_climb": [f("parapet", 0, L, side="right"), f("rock_wall", 0, L, side="left"), f("rock_arch", .66*L, .66*L + 16, clear_width=9.0, crown=5.6)],
     "d1_deepening_arches": [f("parapet", 0, L, side="right"), f("rock_wall", 0, L, side="left")] +
                            [f("stone_arch", a*L, a*L + d, clear_width=9.2, crown=5.8) for a, d in ((.12, 6), (.30, 12), (.48, 22), (.66, 38), (.84, 60))],
     "x1_natural_rock_tunnel": [f("tunnel", 0, L, lining="natural_rock", clear_width=10.5, crown=6.2)],
     "r1_lemon_terraces": [f("rock_wall", .02*L, .25*L, side="right"), f("lemon_terrace", .25*L, .92*L, side="both"), f("farmhouse", .5*L, .5*L + 25, side="left")],
     "r2_inland_tunnel": [f("tunnel", a*L, b*L, lining="rough_limestone", clear_width=9.0, crown=6.0) for a, b in ((0, .16), (.30, .46), (.60, 1))] +
                         [f("lemon_terrace", a*L, b*L, side="both") for a, b in ((.17, .29), (.47, .59))],
    }[sid]


CAMERA = {  # offsets in the contract car frame; focal mm on a 36 mm sensor. Provisional until Motion/ publishes the shared rig.
 "rear_chase": dict(position=[0.35, -7.2, 1.62], target=[0.0, 1.6, 0.92], focal_mm=50.0),
 "tunnel_join": dict(position=[0.0, -7.2, 1.55], target=[0.0, 1.6, 0.92], focal_mm=50.0)}


def main():
    nodes, res = solve(); segs = []
    r = lambda a, n: [round(float(v), n) for v in a]
    for sid in ORDER:
        c, d = SEGS[sid], res[sid]
        n = max(2, int(round(d["L"] / STEP))) + 1
        i = np.round(np.linspace(0, len(d["x"]) - 1, n)).astype(int)
        lane, sh = widths(sid, d["s"], d["L"]); bank = bank_of(d["k"], d["v"])
        dt = float(np.sum(2 * np.diff(d["s"]) / (d["v"][1:] + d["v"][:-1])))

        def pose(j, node):
            psi = float(d["h"][j]); off = float(lane[j]) / 2
            return dict(node=node, position=r([d["x"][j], d["y"][j], d["z"][j]], 4), tangent=r([-math.sin(psi) , math.cos(psi)], 7), heading_rad=round(psi, 7),
                        curvature=0.0, grade=round(float(d["g"][j]), 6), bank_rad=0.0, speed_mps=round(float(d["v"][j]), 3), lane="right", direction="forward",
                        ego_position=r([d["x"][j] + off*math.cos(psi), d["y"][j] + off*math.sin(psi), d["z"][j]], 4), lane_width_m=round(float(lane[j]), 3),
                        camera=dict(CAMERA["tunnel_join" if node in ("N0", "N9") else "rear_chase"]))
        segs.append(dict(
            id=sid, route_group=c["group"], district=c["district"], allowed_successors=SUCC[sid], next_location="elysium" if c["b"] == "N9" else None,
            length_m=round(d["L"], 3), nominal_duration_s=round(dt, 2), speed_limit_mps=c["limit"], lanes=2, directions=[1, -1],
            lane_width_m=[round(float(lane[0]), 3), round(float(lane[-1]), 3)], shoulder_m=[round(float(sh[0]), 3), round(float(sh[-1]), 3)],
            min_radius_m=round(float(1 / max(np.abs(d["k"]).max(), 1e-6)), 1), max_abs_grade=round(float(np.abs(d["g"]).max()), 4),
            acoustic_zone=c["zone"], entry=pose(0, c["a"]), exit=pose(-1, c["b"]),
            closure_adjustment=round(d["dev"], 3), features=feature_spans(sid, d["L"]),
            station_m=r(d["s"][i], 3), control_points=[r(p, 3) for p in zip(d["x"][i], d["y"][i], d["z"][i])],
            heading_rad=r(d["h"][i], 5), curvature=r(d["k"][i], 6), grade=r(d["g"][i], 5), bank_rad=r(bank[i], 5), speed_mps=r(d["v"][i], 3),
            lane_width_profile_m=r(lane[i], 3), shoulder_profile_m=r(sh[i], 3)))
    doc = dict(schema="p992.route/1", location="amalfi", units="m,s,rad", frame="pack-local, Z up, origin at incoming join road centreline, +Y travel direction",
        sea_level_z=SEA_Z, interpolation="cubic Hermite between control points using heading_rad, grade and station_m; never plain linear",
        sign_conventions=dict(curvature="positive bends left", bank_rad="positive raises the right-hand edge", centreline="between the two opposing lanes", ego_offset="+lane_width/2 to the right of the centreline"),
        curve_widening="each lane is widened toward the outside of the bend by min(1.1, 18/R) metres for R < 120 m (10.5 m bus, 6 m wheelbase)",
        generated_by="build_route.py",
        incoming_join=dict(location="alps", node="N0", local_transform="identity", bore_clear_width_m=9.6, crown_m=6.2, straight_m=60, surface_wetness=0.15, carries="P992 snow_on_body_state"),
        outgoing_join=dict(location="elysium", node="N9", bore_clear_width_m=10.5, crown_m=6.2, straight_m=60, shoulder_m=0.75,
                           transform=dict(rotation_z_rad=round(nodes["N9"][1], 7), translation=r(nodes["N9"][0], 4)), rule="Elysium local origin equals this pose; +Y is the travel direction"),
        segments=segs)
    with open(os.path.join(HERE, "route.json"), "w") as f:
        head = json.dumps({k: v for k, v in doc.items() if k != "segments"}, indent=1)[:-2]
        f.write(head + ',\n "segments": [\n' + ",\n".join(json.dumps(s, separators=(",", ":")) for s in segs) + "\n ]\n}\n")
    return nodes, res


if __name__ == "__main__":
    nodes, res = main()
    for k, v in nodes.items(): print(k, np.round(v[0], 1), round(math.degrees(v[1]), 1))
    for k, d in res.items(): print(f"{k:26s} L={d['L']:7.0f} minR={1/np.abs(d['k']).max():6.1f} grade={np.abs(d['g']).max():.3f} v={d['v'].min():.1f}-{d['v'].max():.1f} dev={d['dev']:.2f}")
