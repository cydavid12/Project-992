"""Roads of the two 12 s tunnel clips, laid under the paths that Motion exports. Pure numpy."""
import copy, json, os
import numpy as np
import place as P


DEPARTURE_CUT = P.MOUTH - 8.0
EXT = 12.0


def chunk_edges(surf, extra):
    """Chunk list of the loop road with additional edges, so that pieces end exactly where a lead starts or stops."""
    import road_mesh as rm
    e = sorted({a for a, _, _ in rm.chunks(surf)} | {surf.length} | set(extra)); return [(a, b, 0) for a, b in zip(e, e[1:])]


def lead(surf, track_dir, clip):
    """(Surface of the lead, dict with the loop stations it replaces). The ego lane follows Motion's branch exactly."""
    import road
    meta = json.load(open(os.path.join(track_dir, "track.json"))); f = meta["branch_fields"]; b = np.array(meta["branches"][clip]); b = b[:, [f.index(k) for k in ("x", "y", "z")]]
    d = np.load(os.path.join(track_dir, clip + ".npz")); u0 = float(surf.lane_center("R1", 0.0)); L = surf.length
    ego = lambda s: np.array([surf.point(float(q) % L, u0) for q in s])
    cut = DEPARTURE_CUT; mouth = meta["mouth_from_join"][clip]
    if clip == "departure":
        k = b[b[:, 1] > cut + 6]; p = np.concatenate([ego([cut]), k]); s0, s1, role = P.MOUTH - cut, None, "link_out"
    else:
        join = float(surf.project(*[np.array([q]) for q in b[-1][:2]])[0][0]); cut = join - 8.0
        near = np.hypot(*(b[:, :2] - b[-1, :2]).T) < join - cut + 5; k = b[~near]
        p = np.concatenate([k, ego([cut])]); role = "link_in"; s0 = 0.0; s1 = None
    # 12 m more bore past the dark join, so that neither the car nor the camera ever reaches the end of the tube
    if clip == "departure": e = p[-1] - p[-2]; e /= np.linalg.norm(e); p = np.concatenate([p, [p[-1] + 6 * e, p[-1] + EXT * e]])
    else: e = p[1] - p[0]; e /= np.linalg.norm(e); p = np.concatenate([[p[0] - EXT * e, p[0] - 6 * e], p])
    q = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(p[:, :2], axis=0).T))]); n = int(q[-1] / 9) + 1; g = np.linspace(0, q[-1], n); path = np.stack([_spline(q, p[:, i], g) for i in range(3)], 1)
    seg = copy.deepcopy(P.segment()); seg.update(id="alps-" + clip, loop=False); length = q[-1]
    if clip == "departure": s1 = length; w = [[0, P.LANE], [s0 + 10, P.LANE], [s0 + 42, 0.0], [length, 0.0]]
    else:
        e = surf.frame(cut); seg["exit"] = dict(tangent=[float(v) for v in e["tangent"]], bank=float(e["bank"])); s1 = length - (mouth - (join - cut)); w = [[0, 0.0], [s1 - 42, 0.0], [s1 - 10, P.LANE], [length, P.LANE]]
    seg["lanes"][0]["width"] = w
    seg["tunnels"] = [dict(seg["tunnels"][0], id=clip, role=role, s0=s0, s1=s1, to="amalfi" if clip == "departure" else "iceland", handrail=True)]
    c = path.copy(); err = None
    for _ in range(12):                                                    # shift the control line until the ego lane lies on the path
        seg["control_points"] = c.tolist(); sf = road.Surface(road.Segment(seg)); s = np.linspace(0, sf.length, 241); u = np.asarray(sf.lane_center("R1", s)) * np.ones(len(s))
        pt = np.array([sf.point(a, x) for a, x in zip(s, u)]); t = np.linspace(0, length, 241); w3 = np.stack([_spline(q, p[:, i], t) for i in range(3)], 1); e = w3 - pt
        err = np.abs(e[:, :2]).max(); c = c + np.stack([np.interp(np.linspace(0, 1, n), np.linspace(0, 1, 241), e[:, i]) for i in range(3)], 1)
    return sf, dict(cut=cut, error_m=float(err), mouth=(s0, s1), problems=road.validate(sf))


def _spline(x, y, q):
    """Catmull-Rom through uneven stations."""
    m = np.gradient(y, x); i = np.clip(np.searchsorted(x, q) - 1, 0, len(x) - 2); h = x[i + 1] - x[i]; t = (q - x[i]) / h
    return (2 * t**3 - 3 * t**2 + 1) * y[i] + (t**3 - 2 * t**2 + t) * h * m[i] + (3 * t**2 - 2 * t**3) * y[i + 1] + (t**3 - t**2) * h * m[i + 1]


if __name__ == "__main__":
    import sys
    sf = P.surface()
    for c in ("departure", "arrival"):
        s, m = lead(sf, sys.argv[1], c); print(c, round(s.length, 2), m)
