"""Puts the driving lanes on the lanes the city factory has built: reads cache/worldgen/<place>/network.json (rt/worldgen, wg_net.network_json)."""
import json, os
import numpy as np
from osm_prep import ROOT


def stop_lines(J, slug):
    """The stop lines the city paints (the rule of wg_ground.py, _markings: 2.4 m and the crossing's width before the junction, 1.2 m without a crossing). `at`: middle of the road on the edge an arriving car meets first; `h` its heading there; `u`: metres to the right of `at` of each lane that has to stop."""
    f = os.path.join(ROOT, "Runtime", "worldgen", "districts", slug + ".json"); D = json.load(open(f)) if os.path.exists(f) else {}; wide = D.get("marks", {}).get("cross_len", 3.0); links = {l["id"]: l for l in J["links"]}; out = []
    inner = {i for j in J.get("junctions", []) for i in j["inner"]} if D.get("marks", {}).get("clear_junctions") else set()
    for j in J.get("junctions", []):
        for a in j["arms"]:
            l = links.get(a["link"])
            if not l or l["kind"] == "service" or l["id"] in inner or not a["incoming"] or a["control"] == "none": continue
            q = np.array(l["xyz"])[:, :2]; s = np.r_[0, np.cumsum(np.hypot(*np.diff(q, axis=0).T))]; w = 1 if a["end"] else -1; x = a["s_edge"] - w * (2.4 + wide if a["crossing"] else 1.2)
            near = [r for r in l["lanes"] if r["dir"] == w and (abs(r["s1"] - max(m["s1"] for m in l["lanes"])) < .3 if a["end"] else r["s0"] < .3)]
            if near and 0 < x < l["length"]: out.append(dict(at=[float(np.interp(x * s[-1] / l["length"], s, q[:, k])) for k in (0, 1)], h=a["heading"], u=[r["u"] * w for r in near], control=a["control"]))
    return out


class Built:
    def __init__(self, slug):
        from scipy.spatial import cKDTree
        self.ok = os.path.exists(f := os.path.join(ROOT, "cache", "worldgen", slug, "network.json"))
        self.file = f
        if not self.ok: return
        P, H, Z, S, B, N = [], [], [], [], [], []; self.ways = []; self.sec = []
        J = json.load(open(f)); self.stops = stop_lines(J, slug); self.ST = cKDTree([q["at"] for q in self.stops] or [(1e9, 1e9)])
        for l in J["links"]:
            if l["kind"] == "service": continue
            self.ways.append({int(str(w).lstrip("w")) for w in l["osm"]}); q = np.array(l["xyz"]); s = np.r_[0, np.cumsum(np.hypot(*np.diff(q[:, :2], axis=0).T))]; t = np.linspace(0, s[-1], max(int(s[-1] / 2), 1) + 1); p = np.stack([np.interp(t, s, q[:, k]) for k in range(3)], -1); sl = np.gradient(p[:, 2], t) if len(t) > 1 and s[-1] > 0.1 else np.zeros(len(t)); h = np.gradient(p[:, :2], axis=0); h /= np.maximum(np.hypot(*h.T), 1e-9)[:, None]
            for w in (1, -1):                                 # one cross-section per direction of travel, lanes from the kerb inwards
                for i, x in enumerate(t):
                    u = sorted({r["u"] * w for r in l["lanes"] if r["dir"] in (w, 0) and r["s0"] - .2 <= x * l["length"] / max(s[-1], 1e-6) <= r["s1"] + .2}, reverse=True)
                    if u: N.append(len(self.ways) - 1); B.append(bool(l.get("bridge"))); P.append(p[i, :2]); H.append(h[i] * w); Z.append(p[i, 2]); S.append(sl[i] * w); self.sec.append(u)
        self.P, self.H, self.Z = np.array(P), np.array(H), np.array(Z); self.S = np.array(S); self.B = np.array(B); self.N = np.array(N); self.T = cKDTree(self.P)

    def snap(self, lanes, left=False):
        """Moves the lanes of one road sideways onto the built ones. Returns (lanes, share of the length that was matched)."""
        from scipy.ndimage import gaussian_filter1d, median_filter
        out, hit, n = [], 0, 0; N = len(lanes); at = []; fit = {}
        def spot(u, k, l):                                    # where lane l lies when the road's kerb lane is number k of the built ones
            j = l + k; return u[0] - 3.0 * j if j < 0 else u[j] if j < len(u) else u[-1] - 3.0 * (j - len(u) + 1)
        for l, q in enumerate(lanes):
            h = np.gradient(q, axis=0); h /= np.maximum(np.hypot(*h.T), 1e-9)[:, None]; at.append([None] * len(q))
            for i, c in enumerate(self.T.query_ball_point(q, 14.0)):
                c = np.array(c, int)
                if not len(c): continue
                v = q[i] - self.P[c]; a = np.abs((v * self.H[c]).sum(1)); k = (self.H[c] @ h[i] > 0.93) & (a < 2.5)
                if not k.any(): continue
                c = c[k]; m = [np.abs(np.array(self.sec[x]) - (q[i] - self.P[x]) @ np.array([self.H[x][1], -self.H[x][0]])).min() for x in c]; x = c[int(np.argmin(m))]; o = float((q[i] - self.P[x]) @ np.array([self.H[x][1], -self.H[x][0]])); u = self.sec[x]
                key = (int(self.N[x]), len(u)); at[l][i] = (u, o, key); fit.setdefault(key, []).append((u, o, l))
        # All lanes of a road move together. Counted from the kerb, as a rule; where that is too far for one of them (a slip lane is built there that this road does not have) from the
        # built lane they lie nearest to. Each for itself, one lane stayed and its neighbour moved: 0.1 m apart for 25 m on the MacArthur Causeway.
        first = {}
        for key, v in fit.items():
            far = lambda k: [abs(spot(u, k, l) - o) for u, o, l in v]; first[key] = 0
            if np.quantile(far(0), 0.9) >= 5.5: first[key] = min(range(min(key[1] - N, 0), max(key[1] - N, 0) + 1), key=lambda k: (np.median(far(k)), abs(k)))
        for l, q in enumerate(lanes):
            h = np.gradient(q, axis=0); h /= np.maximum(np.hypot(*h.T), 1e-9)[:, None]; r = np.stack([h[:, 1], -h[:, 0]], -1); d = np.full(len(q), np.nan)
            for i, x in enumerate(at[l]):
                if x is not None and abs(s := spot(x[0], first[x[2]], l) - x[1]) < 5.5: d[i] = s
            g = np.isfinite(d); hit += g.sum(); n += len(d)
            if g.mean() > 0.4:
                f = np.interp(np.arange(len(d)), np.flatnonzero(g), d[g]); k = min(7, len(f)) | 1; f = gaussian_filter1d(median_filter(f, k, mode="nearest"), 2.0, mode="nearest"); q = q + r * f[:, None]
            out.append(q)
        return out, hit / max(n, 1)

    def stop(self, q):
        """Metres from the end of a driving lane back to the painted line it has to stop at (negative: the lane ends that much before it), or None."""
        t = q[-1] - q[max(len(q) - 3, 0)]; t = t / max(np.hypot(*t), 1e-9); best = None
        for n in self.ST.query_ball_point(q[-1], 40.0):
            S = self.stops[n]; h = np.array(S["h"]); d = q[-1] - np.array(S["at"]); x = float(d @ h)
            if h @ t < 0.9 or not -8.0 < x < 25.0: continue
            u = float((d - (t * x / max(h @ t, .5))) @ np.array([h[1], -h[0]]))          # where the lane passes the line
            if min(abs(u - r) for r in S["u"]) < 2.2 and (best is None or x > best): best = x          # the first line on the way counts
        return best

    def height(self, xy, bridge=False, ways=frozenset()):
        """Height of the built road that runs the same way on the same level (a road below or above it does not count)."""
        h = np.gradient(xy, axis=0) if len(xy) > 1 else np.zeros_like(xy); h /= np.maximum(np.hypot(*h.T), 1e-9)[:, None]; out = np.full(len(xy), np.nan)
        for i, c in enumerate(self.T.query_ball_point(xy, 9.0)):
            c = np.array(c, int)
            if len(c): c = c[np.abs(self.H[c] @ h[i]) > 0.9]
            if len(c): same = np.array([bool(ways & self.ways[n]) for n in self.N[c]]); c = c[same] if same.any() else c if np.ptp(self.Z[c]) < 1.0 else c[self.B[c] == bridge]      # its own street first; then the only one there; else the one on the same level
            if len(c): out[i] = self.at(c[np.argmin(np.hypot(*(self.P[c] - xy[i]).T))], xy[i])
        return out

    def at(self, c, xy):
        """Height of the built road at cross-section(s) c, carried along its slope to the point xy."""
        d = xy - self.P[c]; h = self.H[c]; return self.Z[c] + self.S[c] * np.clip(d[..., 0] * h[..., 0] + d[..., 1] * h[..., 1], -2.5, 2.5)

    def miss(self, q):
        """Distance from each point to the nearest built lane going the same way."""
        h = np.gradient(q, axis=0); h /= np.maximum(np.hypot(*h.T), 1e-9)[:, None]; r = []
        for p, t, c in zip(q, h, self.T.query_ball_point(q, 14.0)):
            v = [np.abs(np.array(self.sec[x]) - (p - self.P[x]) @ np.array([self.H[x][1], -self.H[x][0]])).min() for x in c if self.H[x] @ t > .93 and abs((p - self.P[x]) @ self.H[x]) < 2.5]
            if v: r.append(min(v))
        return r
