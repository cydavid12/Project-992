"""Checks of the themed link tunnels without Blender: python3 World/tunnel_check.py   (about a minute, exit 1 on failure)"""
import hashlib, json, math, os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import road, tunnel, tunnel_theme as tt


def seg(place, half, L=300.0, n=130.0):
    left = place in tt.LEFT_HAND
    t = dict(id="t", role="link_out", s0=L - n) if half == "out" else dict(id="t", role="link_in", s0=0, s1=n)
    return road.Surface(road.Segment(dict(id=place + half, location=place, control_points=[[0, y, 0] for y in np.linspace(0, L, 7)], shoulder=.5,
        lanes=[dict(id="A", width=3.25, dir=1), dict(id="B", width=3.25, dir=1)], ego_lane="A" if left else "B", tunnels=[dict(t, style="themed")])))


def clearance(surf, t, m):
    """Anything hanging in the driving space inside the bore: lane and shoulder width, up to 4.5 m."""
    v = m.merged()["verts"]
    s, u = surf.project(v[:, 0], v[:, 1])[:2]
    keep = (s > t["s0"] + .5) & (s < t["s1"] - .5)
    s, u, z = s[keep], u[keep], v[keep, 2]
    l, r = surf.c.lerp(surf.side_t["left"]["cum"][1], s), surf.c.lerp(surf.side_t["right"]["cum"][1], s)
    h = z - surf.point(s, 0 * s)[:, 2]
    return int(((u > -l) & (u < r) & (h < 4.5) & (h > .3)).sum())


def section(surf, d):
    t = surf.seg.tunnels[0]
    sp = tt.plan(surf, t)
    s = np.array([sp["join"] + (-d if sp["role"] == "link_out" else d)])
    U, Z, *_ = tt.Ctx(surf, sp, -1e9, 1e9, None).section(s, tt._index(False)[0])
    return U[0] - float(surf.ego_pose(float(s[0]))["pos"][0]), Z[0]


def link(i):
    p, log, bad = tt.ORDER[i], [], []
    n = tt.next_of(p)
    a, b = seg(p, "out"), seg(n, "in")
    for surf in (a, b):
        t = surf.seg.tunnels[0]
        m = tt.chunk(surf, t, 0, surf.length, 1)
        v = m.merged()["verts"]
        c = clearance(surf, t, m)
        if not np.isfinite(v).all() or c:
            bad.append(f"{surf.seg.id}: {c} points inside the driving space, finite {np.isfinite(v).all()}")
        if i < 2 and hashlib.md5(tt.chunk(surf, t, 0, surf.length, 1).merged()["verts"].tobytes()).digest() != hashlib.md5(v.tobytes()).digest():
            bad.append(f"{surf.seg.id}: not repeatable")
    gap = max(np.abs(np.r_[section(a, d)] - np.r_[section(b, d)]).max() for d in (0.0, 10.0, 25.0, 39.0))
    log.append(f"{p:9s} -> {n:9s} faces {sum(len(f) for f, _ in m.f):6d}  dark-section difference {gap * 1000:.3f} mm  partition {tt.plan(a, a.seg.tunnels[0])['swap']}/{tt.plan(b, b.seg.tunnels[0])['swap']}")
    if gap > .001:
        bad.append(f"{p}->{n}: halves differ by {gap:.4f} m in the dark section")

    return log, bad


def routes(slug):
    log, bad = [], []
    f = os.path.join(HERE, "..", "Locations", slug, "route.json")
    if not os.path.exists(f):
        log.append(slug + " " + "no route.json here")
        return log, bad
    d = json.load(open(f))
    for q in d.get("segments", []):
        if not isinstance(q, dict) or not all(isinstance(t, dict) for t in q.get("tunnels") or []):
            log.append(f"{slug}: not in the ROAD_API segment form, skipped")
            break
        if any(t.get("role", "") in ("link_in", "link_out") for t in q.get("tunnels") or []):
            try:
                s = road.Surface(road.load_segment(f, q["id"]))
                for t in s.seg.tunnels:
                    if t["role"] == "internal":
                        continue
                    t["style"] = "themed"
                    e = (s.length - 140, s.length) if t["role"] == "link_out" else (0, 140)
                    m = tt.chunk(s, t, *e, 2)
                    log.append(f"{slug} {q['id']} {t['role']} {t['s1'] - t['s0']:.0f} m: ok, {clearance(s, t, m)} points in the driving space")
            except Exception as x:
                bad.append(f"{slug} {q['id']}: {x!r}")
    return log, bad


if __name__ == "__main__":
    from multiprocessing import Pool
    with Pool(min(4, os.cpu_count())) as pool:
        jobs = pool.map_async(link, range(10), 1), pool.map_async(routes, ("norway", "iceland", "swiss-alps", "amalfi", "miami", "dubai", "elysium", "nocturne", "new-york", "tokyo"), 1)
        res = [r for j in jobs for r in j.get()]
    print("\n".join(x for log, _ in res for x in log))
    bad = [x for _, b in res for x in b]
    print("\n".join(["FAILED"] + bad) if bad else "ALL OK")
    sys.exit(bool(bad))
