"""Does a car drive through anything of the city that is really drawn? Every lane and every turn within `near` metres of the drive (the Porsche's own way and that of all traffic about it), swept with the body of a car,
against the true triangles of the packed tiles: houses, facades, parapets, posts, signs, street furniture. Trunks and plants: Runtime/worldgen/wg_camera.py and director/solids.gd.
python3 through.py miami [near=150] [worlds=<repo>/cache/worlds] [graph=<file>] [json=<file>]      about ten minutes; exit code 1 when the drive itself is touched
A body is 4.6 x 1.9 m, looked at from 0.35 to 1.25 m over the road (a kerb or a gutter is no contact), less 5 cm all round."""
import collections, json, os, subprocess, sys, tempfile, time
import numpy as np
from scipy.spatial import cKDTree
from tight import G, HERE, OUT
LONG, WIDE, LOW, HIGH, STEP = 4.57, 1.90, .35, 1.25, .28
A = dict(a.split("=") for a in sys.argv[2:]); slug = sys.argv[1]; R = os.path.abspath(f"{HERE}/../../.."); g = G(A.get("graph", f"{OUT}/{slug}.p9g")); J = json.load(open(f"{HERE}/../paths/{slug}.json")); near = float(A.get("near", 150))
nl, line = g.nl, np.array(J["line"]).reshape(-1, 3); on = set(map(int, J["edges"])); turns = {nl + t for t in J["turns"]}; T = cKDTree(line[:, [0, 2]]); P, H, L = [], [], []
for l in range(nl + len(g.conn_to)):
    if l >= nl and g.conn_jump[l - nl] or g.lane_len[l] < .5: continue
    if T.query([g.px[g.lane_p0[l]], g.pz[g.lane_p0[l]]])[0] > near + 60: continue
    q = g.line(l, .5); h = np.gradient(q, axis=0); d = T.query(q[:, [0, 2]])[0] < near; h /= np.maximum(np.hypot(h[:, 0], h[:, 2]), 1e-6)[:, None]; P.append(q[d]); H.append(h[d][:, [0, 2]]); L.append(np.full(int(d.sum()), l))
P, H, L = map(np.concatenate, (P, H, L)); K = cKDTree(P[:, [0, 2]]); print(len(P), "places of", len(set(L.tolist())), "lanes and turns", flush=True)
c = np.unique(np.floor(P[:, [0, 2]] / 8).astype(np.int32), axis=0); c = np.unique(np.concatenate([c + (x, y) for x in (-1, 0, 1) for y in (-1, 0, 1)]), axis=0).astype(np.int32); cell = {tuple(x) for x in c.tolist()}; lo, span = c.min(0), c.max(0) - c.min(0) + 1; grid = np.zeros(span, bool); grid[tuple((c - lo).T)] = True
def close(xz): i = np.floor(xz / 8).astype(int) - lo; k = ((i >= 0) & (i < span)).all(1); r = np.zeros(len(xz), bool); r[k] = grid[tuple(i[k].T)]; return r
D = tempfile.mkdtemp(); c.tofile(f"{D}/cells"); os.mkdir(f"{D}/pipe"); pr = subprocess.Popen(["godot", "--headless", "--path", f"{R}/Runtime/app", "-s", f"{HERE}/through.gd", "--", f"cells={D}/cells", f"out={D}/pipe", f"worlds={A.get('worlds', R + '/cache/worlds')}"], stdout=open(f"{D}/log", "w"), stderr=subprocess.STDOUT)
hits = collections.defaultdict(list); meshes = tris = 0; low, high = P[:, 1].min() + LOW, P[:, 1].max() + HIGH
def tiles():
    n = 0
    while True:
        p = f"{D}/pipe/tile_{n:04d}"
        if os.path.exists(p):
            with open(p, "rb") as f: yield f
            os.remove(p); n += 1
        elif os.path.exists(f"{D}/pipe/tile_done") or pr.poll() is not None: return
        else: time.sleep(.05)


for f in tiles():
    while True:
        b = f.read(4)
        if len(b) < 4: break
        name = f.read(int.from_bytes(b, "little")).decode(); n = int.from_bytes(f.read(4), "little"); t = np.frombuffer(f.read(n * 12), "<f4").reshape(-1, 3, 3).astype(float); meshes += 1; tris += len(t)
        a, z = t.min(1), t.max(1); k = (z[:, 1] > low) & (a[:, 1] < high) & (z[:, 1] - a[:, 1] > .02); t, a, z = t[k], a[k], z[k]
        if not len(t): continue
        small = (z - a)[:, [0, 2]].max(1) < 8; t = t[~small | close(((a + z) / 2)[:, [0, 2]])]
        if not len(t): continue
        a, z = t[:, :, 1].min(1), t[:, :, 1].max(1); Q = []
        for y in np.arange(np.floor(low / STEP) * STEP, high + STEP, STEP):      # cut at heights 0.28 m apart: lines in the plan
            s = t[(a < y) & (z >= y)]
            if not len(s): continue
            e = [];
            for i, j in ((0, 1), (1, 2), (2, 0)):
                u = (y - s[:, i, 1]) / np.where(np.abs(s[:, j, 1] - s[:, i, 1]) < 1e-9, 1e-9, s[:, j, 1] - s[:, i, 1]); e.append(np.where(((u >= 0) & (u <= 1))[:, None], s[:, i] + (s[:, j] - s[:, i]) * u[:, None], np.nan))
            e = np.stack(e, 1); p = np.nanmin(np.where(np.isnan(e), np.inf, e), 1); ok = ~np.isnan(e[:, :, 0]); first = ok.argmax(1); last = 2 - ok[:, ::-1].argmax(1); r = np.arange(len(e)); p, q = e[r, first], e[r, last]
            m = np.clip(np.ceil(np.hypot(*(q - p)[:, [0, 2]].T) / .25).astype(int), 1, 400) + 1; i = np.repeat(np.arange(len(p)), m); w = (np.arange(m.sum()) - np.repeat(np.r_[0, np.cumsum(m)[:-1]], m)) / np.repeat(m - 1, m); Q.append(np.c_[(p[i] + (q - p)[i] * w[:, None])[:, [0, 2]], np.full(len(i), y)])
        if not Q: continue
        Q = np.concatenate(Q); Q = Q[close(Q[:, :2])]
        if len(Q) == 0: continue
        Q = np.unique(np.round(Q, 1), axis=0); dist, _ = K.query(Q[:, :2], distance_upper_bound=2.5)
        Q = Q[np.isfinite(dist)]
        for q, I in zip(Q, K.query_ball_point(Q[:, :2], np.hypot(LONG, WIDE) / 2)):
            I = np.array(I, int); y = q[2] - P[I, 1]; I = I[(y > LOW) & (y < HIGH)]
            if not len(I): continue
            v = q[:2] - P[I][:, [0, 2]]; x = np.abs((v * H[I]).sum(1)); w = np.abs(v[:, 0] * -H[I, 1] + v[:, 1] * H[I, 0]); k = (x < LONG / 2 - .05) & (w < WIDE / 2 - .05)
            for i, u in zip(I[k], w[k]): hits[int(L[i]), name.rstrip("0123456789_")].append((WIDE / 2 - u, *q, *P[i]))
pr.wait(); print(open(f"{D}/log").read().strip().splitlines()[-1] if os.path.getsize(f"{D}/log") else "", meshes, "meshes", tris, "triangles"); out = []
say = lambda l: f"road {g.lane_edge[l]}.{g.lane_idx[l]}" if l < nl else f"turn {l} ({g.lane_edge[g.conn_from[l - nl]]}>{g.lane_edge[g.conn_to[l - nl]]})"
for (l, name), v in hits.items():
    m = max(v); own = l in turns or l < nl and int(g.lane_edge[l]) in on; i = T.query([m[4], m[6]])[1]; e = int(g.lane_edge[l] if l < nl else g.lane_edge[g.conn_from[l - nl]]); out.append(dict(own=own, km=round(float(i) * J["step_m"] / 1000, 2), off=round(float(T.query([m[4], m[6]])[0])), way=say(l), street=g.m["names"][g.edge_name[e]], what=name, deep=round(float(m[0]), 2), x=round(float(m[1]), 1), z=round(float(m[2]), 1), up=round(float(m[3] - m[5]), 2), points=len(v)))
out.sort(key=lambda q: (not q["own"], q["km"])); json.dump(out, open(A.get("json", f"{D}/through.json"), "w"))
for q in out:
    if q["own"] or "all" in A or len(out) < 60: print(("DRIVE " if q["own"] else "      ") + "km {km:5.2f} {off:3d} m off, {way} {street}: {what}, {deep} m into the car at x {x} z {z}, {up} m up ({points})".format(**q))
print(sum(q["own"] for q in out), "contacts on the roads of the drive,", len(out), "on all roads within", near, "m"); sys.exit(any(q["own"] for q in out))
