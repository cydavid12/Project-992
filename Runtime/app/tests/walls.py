#!/usr/bin/env python3
"""Does anybody walk, stand or sit in a wall? The whole lap of the real city, everybody who is drawn, against its real triangles.
  python3 Runtime/app/tests/walls.py [--cast=<cast.p9ca>] [--jobs=3] [--quarters=0,1,2,3] [--shift=0] [--out=<dir>] [--keep] [--list=20]
Drives the app without a picture (tests/walls.gd, four quarters at four hours; --shift=1..3 moves the hours on), writes down every person, dog and car within 120 m twice a second of drive and measures
(Runtime/cast/export/walls.py) the body, 0.25 m in radius and 0.3 to 1.7 m high, against houses, fronts, furniture, trunks, bushes, parked and moving cars and the Porsche, and the feet against the ground that is drawn.
Needs the built city: cache/worldgen, cache/facades, cache/worlds and the plugged-in app. P992_CACHE=<repo>/cache when it lies in another checkout. About 10 minutes, 5 GB. Exit code 0: nobody.
Not seen by it: arms and bags wider than the body, things of shows (tents, tables), what is hidden behind a house (counted all the same)."""
import collections, json, math, os, subprocess, sys, time
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, "..", "..", "..")); sys.path.insert(0, os.path.join(ROOT, "Runtime", "cast", "export"))
from scipy.spatial import cKDTree  # noqa: E402
import store  # noqa: E402
import walls  # noqa: E402
KIND = ["walker", "jogger", "dog", "standing", "sitting", "show", "crossing", "actor"]; TIME = ["12:30", "17:40", "08:10", "21:30"]; FOOT = .07


def light(home, cast):
    """The city for a drive without a picture: the same list of tiles, every one an empty scene."""
    src = os.path.join(walls.CACHE, "worlds", "miami"); d = os.path.join(home, "Project 992", "worlds", "miami"); os.makedirs(d, exist_ok=True); w = json.load(open(os.path.join(src, "world.json")))
    for t in w["tiles"]:
        for l in t["lods"]:
            l["file"] = "empty.scn"
    json.dump(w, open(os.path.join(d, "world.json"), "w")); open(os.path.join(home, "e.gd"), "w").write("extends SceneTree\nfunc _init() -> void:\n\tvar n := Node3D.new(); var s := PackedScene.new(); s.pack(n); ResourceSaver.save(s, OS.get_cmdline_user_args()[0]); n.free(); quit()\n")
    subprocess.run(["godot", "--headless", "--path", os.path.join(ROOT, "Runtime", "app"), "-s", os.path.join(home, "e.gd"), "--", os.path.join(d, "empty.scn")], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
    for f in [f for f in os.listdir(src) if f.startswith("director")] + ["cast.p9ca"]:
        p = os.path.join(d, f)
        if os.path.lexists(p):
            os.remove(p)
        os.symlink(os.path.abspath(cast) if f == "cast.p9ca" else os.path.join(src, f), p)


def drive(out, cast, quarters, jobs, shift):
    todo, run, ok = list(quarters), {}, True
    while todo or run:
        while todo and len(run) < jobs:
            q = todo.pop(0); home = os.path.join(out, "home%d" % q); light(home, cast); e = dict(os.environ, XDG_DATA_HOME=home, XDG_CONFIG_HOME=home, XDG_CACHE_HOME=home)
            run[q] = subprocess.Popen(["godot", "--headless", "--audio-driver", "Dummy", "--path", os.path.join(ROOT, "Runtime", "app"), "-s", "tests/walls.gd", "--", "--record=" + os.path.join(out, "q%d.f32" % q), "--quarter=%d" % q, "--time=2026-06-20T" + TIME[(q + shift) % 4], "--step=0.2", "--world=miami", "--preset=high", "--seed=%d" % (41 + q)], env=e, stdout=open(os.path.join(out, "q%d.log" % q), "w"), stderr=subprocess.STDOUT)
        for q in [q for q in run if run[q].poll() is not None]:
            log = open(os.path.join(out, "q%d.log" % q)).read(); bad = [l for l in log.split("\n") if "SCRIPT ERROR" in l or "Parse Error" in l]; ok &= run.pop(q).returncode == 0 and not bad; print("\n".join([l for l in log.split("\n") if l.startswith("walls:")] + bad[:5]), flush=True)
        time.sleep(1)
    return ok


def boxes(p, t, cars, me=False):
    """How deep each body stands in a car of the same moment (metres, 0: not)."""
    out = np.zeros(len(p)); by = collections.defaultdict(list)
    for r in cars:
        by[r[0]].append(r)
    for u in np.unique(t):
        c = np.array(by.get(u, []))
        if not len(c):
            continue
        k = np.nonzero(t == u)[0]; d = p[k][:, None] - c[None, :, 3:6]; f = np.stack([-np.sin(c[:, 6]), -np.cos(c[:, 6])], 1); a = np.abs(d[..., 0] * f[:, 0] + d[..., 2] * f[:, 1]) - c[:, 7] / 2; b = np.abs(-d[..., 0] * f[:, 1] + d[..., 2] * f[:, 0]) - c[:, 8] / 2
        o = np.hypot(np.maximum(a, 0), np.maximum(b, 0)); o = np.where(np.abs(d[..., 1]) < 1.5, walls.BODY - o, 0); out[k] = np.maximum(out[k], o.max(1))
    return out


def judge(W, out, quarters, most):
    ways = np.r_[0, np.cumsum(np.hypot(*np.diff(W.line[:, [0, 2]], axis=0).T))]; total = collections.Counter(); seen = collections.Counter(); ocean = []; km = 0; list_ = []; together = [0, 0]
    for q in quarters:
        a = np.fromfile(os.path.join(out, "q%d.f32" % q), np.float32).reshape(-1, 10).astype(float); me = a[a[:, 1] == 21]; cam = a[a[:, 1] == 22]; ti = {t: i for i, t in enumerate(me[:, 0])}; k = (a[:, 1] < 20) & (a[:, 9] == 1); p = a[k]; i = np.array([ti[t] for t in p[:, 0]])
        near = np.hypot(p[:, 3] - me[i, 3], p[:, 5] - me[i, 5]) < 120; p, i = p[near], i[near]; f = np.stack([-np.sin(cam[i, 6]), -np.cos(cam[i, 6])], 1); v = p[:, [3, 5]] - cam[i][:, [3, 5]]; ahead = (v * f).sum(1) > .84 * np.hypot(*v.T)      # 33 degrees to either side
        km += np.hypot(*np.diff(me[:, [3, 5]], axis=0).T).clip(0, 40).sum() / 1000; P = p[:, 3:6]; n = p[:, 1].astype(int); y, m = W.ground(P, .6, 1.2)
        for o in ((.04, 0), (-.04, 0), (0, .04), (0, -.04)):                     # a crack between two pieces of ground is no hole
            k = np.isnan(y); y[k] = W.ground(P[k] + [o[0], 0, o[1]], .6, 1.2)[0]
        for a_ in np.arange(8) * math.pi / 4:                                   # who crosses a road is on his way up or down a kerb
            k = np.nonzero((n == 6) & (np.abs(P[:, 1] - y) > FOOT))[0]; h = W.ground(P[k] + [.35 * math.cos(a_), 0, .35 * math.sin(a_)], .6, 1.2)[0]; k, h = k[np.abs(P[k, 1] - h) <= FOOT], h[np.abs(P[k, 1] - h) <= FOOT]; y[k] = h
        d, w = W.clear(np.c_[P[:, 0], np.where(np.isnan(y), P[:, 1], y), P[:, 2]], True); sit = n == 4; d[sit], w[sit] = W.clear(np.c_[P[sit, 0], np.where(np.isnan(y[sit]), P[sit, 1], y[sit]), P[sit, 2]], True, 2)      # the bench itself is no wall
        hit = (d < walls.BODY - .02) & (n != 2); dog = (n == 2) & (d < .12); g = P[:, 1] - y; fault = {}      # a dog is slim
        for j, s in enumerate(walls.KINDS):
            fault["in " + s] = (hit | dog) & (w == j)
        fault["feet over the ground"] = g > FOOT; fault["feet in the ground"] = g < -FOOT; fault["no ground drawn"] = np.isnan(y)
        for s, c in (("in a moving car", 20), ("in the Porsche", 21), ("in a car at the kerb", 23)):
            fault[s] = boxes(P, p[:, 0], a[a[:, 1] == c]) > .05
        s = np.interp(np.array([np.argmin(np.hypot(W.line[:, 0] - x, W.line[:, 2] - z)) for x, z in me[:, [3, 5]]]), np.arange(len(ways)), ways) / 1000
        for what, b in fault.items():
            for kind in np.unique(n[b]):
                c = b & (n == kind); who = {(a_, round(s[j] / .3)) for a_, j in zip(p[c, 2], i[c])}; total[what, KIND[kind]] += len(who); look = c & ahead; seen[what, KIND[kind]] += len({(a_, round(s[j] / .3)) for a_, j in zip(p[look, 2], i[look])})
                for j in np.nonzero(look)[0][:: max(1, look.sum() // 6)][:6]:
                    list_.append("  km %5.2f %-22s %-9s at %.1f, %.2f, %.1f  %4.0f m away" % (s[i[j]], what, KIND[kind], *P[j], np.hypot(*v[j])))
        touch = many = 0                                                        # people in people: no fault here, but said
        for u in np.unique(i):
            q_ = P[(i == u) & (n != 2)][:, [0, 2]]; touch += len(cKDTree(q_).query_pairs(.36)) if len(q_) > 1 else 0; many += len(q_)
        together[0] += touch; together[1] += many
        cnt = np.bincount(i, minlength=len(me)); inview = np.bincount(i[ahead], minlength=len(me)); names = W.near_ocean(me[:, [3, 5]]) if hasattr(W, "near_ocean") else np.zeros(len(me), bool)
        print("quarter %d, %s: %d looks, people within 120 m %.0f, in the lens %.1f on average" % (q, TIME[q], len(me), cnt.mean(), inview.mean()) + (", on Ocean Drive %.0f and %.1f" % (cnt[names].mean(), inview[names].mean()) if names.any() else "") + "; by kind " + str({KIND[c]: round(float((n == c).sum() / len(me)), 1) for c in np.unique(n)}))
    print("\npairs of people less than 0.36 m apart: %.1f in a thousand" % (1000 * together[0] / max(together[1], 1)))
    print("%.1f km. People (each counted once in 300 m) with a fault, and those of them in the lens:" % km)
    for k in sorted(total, key=lambda k: -total[k]):
        print("  %-24s %-9s %6d %6d   %.2f per km" % (*k, total[k], seen[k], seen[k] / km))
    print("\n".join(list_[:: max(1, len(list_) // most)][:most] if most else [])); return sum(total.values()), sum(seen.values())


def main():
    A = dict((a.lstrip("-").split("=", 1) + ["1"])[:2] for a in sys.argv[1:]); out = os.path.abspath(A.get("out", os.path.join(ROOT, "cache", "walls"))); os.makedirs(out, exist_ok=True); cast = A.get("cast", os.path.join(walls.CACHE, "worlds", "miami", "cast.p9ca")); quarters = [int(q) for q in A.get("quarters", "0,1,2,3").split(",")]; ok = True
    if "keep" not in A:
        ok = drive(out, cast, quarters, int(A.get("jobs", "3")), int(A.get("shift", "0")))
    W = walls.city("miami")
    net = json.load(open(os.path.join(walls.CACHE, "worldgen", "miami", "network.json"))); o = np.array([(p[0], -p[1]) for l in net["links"] if l["name"] == "Ocean Drive" for p in l["xyz"]]); W.near_ocean = lambda q: np.array([np.hypot(*(o - x).T).min() < 25 for x in q])
    every, lens = judge(W, out, quarters, int(A.get("list", "24"))); print("walls: %s, %d faults, %d in the lens" % ("good" if ok and not every else "FAULT", every, lens)); sys.exit(0 if ok and not every else 1)


if __name__ == "__main__":
    main()
