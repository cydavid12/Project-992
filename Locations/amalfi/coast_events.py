"""Rare events of the Amalfi lap, imported only when a build asks for one. Ids and picture areas: render_events.json."""
import math
import bpy
import numpy as np
import layout
from dress import mesh, simple

W = 2 * math.pi


def add(A, events):
    made = []
    for e in events:
        fn = {"three-sails": sails, "bay-dolphins": dolphins, "vintage-line": vintage, "lemon-spill": lemons, "coach-squeeze": coach}[e]; made += fn(A) or []
    A._movers += made


# ------------------------------------------------------------------ sea
def canvas(name, col):
    """Sailcloth: the sun shines through it, so the shaded side glows too."""
    m = bpy.data.materials.new(name); m.use_nodes = True; t = m.node_tree; t.nodes.clear(); from terrain_mat import NT; nt = NT(t)
    nt("ShaderNodeOutputMaterial", None, None, Surface=nt("ShaderNodeMixShader", 0, None, _0=.52, _1=nt("ShaderNodeBsdfDiffuse", 0, None, Color=col), _2=nt("ShaderNodeBsdfTranslucent", 0, None, Color=col))); return m


def yacht(name, sail, hull_col, seed):
    """A 10 m cruising sloop, bow +Y, waterline at 0: hull, coachroof, mast, boom, cambered main and jib."""
    hull, deck, cloth, dark = simple(f"AM_Hull{seed}", hull_col, .3), simple("AM_YachtDeck", (.62, .56, .46), .6), canvas(f"AM_Sail{seed}", sail), simple("AM_YachtDark", (.05, .055, .06), .4); V, F, M = [], [], []
    def add_(v, f, m):
        n = len(V); V.extend(map(tuple, np.asarray(v, float))); F.extend(tuple(q + n for q in g) for g in f); M.extend([m] * len(f))
    t = np.linspace(-1, 1, 21); h = 1.6 * np.where(t > -.2, np.maximum(1 - ((t + .2) / 1.2) ** 2, 0) ** .8, 1 - .16 * ((t + .2) / .8) ** 2) + .02; sh = 1.0 + .25 * t ** 2 + .15 * t
    for sg in (1, -1):
        r = [np.c_[sg * h * a, 5 * t * b, np.where(np.isnan(z), sh, z) + 0 * t] for a, b, z in ((.35, .86, -.45), (.86, .93, .10), (1., 1., np.nan))]
        for k in (0, 1):
            add_(np.r_[r[k], r[k + 1]], [(i, i + 1, i + 22, i + 21)[::sg] for i in range(20)], 0)
    add_(np.r_[np.c_[h, 5 * t, sh], np.c_[-h, 5 * t, sh]], [(i, i + 1, i + 22, i + 21) for i in range(20)], 1); add_([(1.2, -5, .1), (1.35, -5, 1.1), (-1.35, -5, 1.1), (-1.2, -5, .1)], [(0, 1, 2, 3)], 0)
    def box(x, y0, y1, z0, z1, m, tp=.8):
        add_([(sx * x * (1 if z == z0 else tp), y, z) for z in (z0, z1) for sx, y in ((-1, y0), (1, y0), (1, y1), (-1, y1))], [(4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], m)
    box(.8, -1.2, 2.2, 1.05, 1.5, 0); box(.82, -.9, 1.9, 1.2, 1.38, 3, .97); box(.07, .55, .70, 1.0, 13.2, 3, .7); box(.05, -3.4, .6, 2.15, 2.27, 3, 1)
    for y, x in ((-3.4, .5), (-2.6, -.6)):
        box(.2, y, y + .3, 1.0, 1.75, 3); [M.__setitem__(i, 1) for i in range(len(M) - 2, len(M))]
    def sail_(tack, clew, head, belly, ns=9, nt=15):
        a, b, c = map(np.array, (tack, clew, head)); P = []
        for j in range(nt):
            v = j / (nt - 1); l, r = a + (c - a) * v, b + (c - b) * v
            for i in range(ns):
                u = i / (ns - 1); q = l + (r - l) * u; q = q + [belly * 4 * u * (1 - u) * (1 - u * .35) * (1 - v * .6), 0, 0]; q[1] -= .28 * math.sin(math.pi * v) * u; P.append(q)
        add_(P, [(j * ns + i, j * ns + i + 1, (j + 1) * ns + i + 1, (j + 1) * ns + i) for j in range(nt - 1) for i in range(ns - 1)], 2)
    sail_((0, .5, 2.35), (.75, -3.3, 2.35), (0, .5, 12.9), .38); sail_((0, 4.75, 1.35), (.7, .1, 1.7), (0, .85, 11.8), .45)
    me = bpy.data.meshes.new(name); me.from_pydata(V, [], F); [me.materials.append(m) for m in (hull, deck, cloth, dark)]; me.polygons.foreach_set("material_index", M); me.update(); return me


def sails(A):
    """Three yachts come round the village headland on one tack and stand out to sea. f0 is in the tunnel, f1 in the street: nobody sees them begin."""
    import street
    col = bpy.data.collections["AM_Life"]; out = []; P = np.array([(270., 560.), (292., 505.), (325., 440.), (355., 375.), (420., 230.)]); k = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]; u = np.linspace(0, k[-1], 200); Q = np.stack([np.interp(u, k, P[:, i]) for i in (0, 1)], 1)
    for _ in range(60):
        Q[1:-1] = (Q[:-2] + 2 * Q[1:-1] + Q[2:]) / 4
    wk = street.wake("AM_SailWake", 4.6, -4.8, 60, .20, 2.4, 16)
    for i, (gap, side, v, c, h) in enumerate(((0., 0., 5.6, (.80, .79, .75), (.78, .78, .76)), (38., 9., 5.4, (.80, .78, .72), (.03, .055, .12)), (70., -6., 5.7, (.74, .70, .60), (.52, .50, .46)))):
        o = bpy.data.objects.new(f"AM_Yacht{i}", yacht(f"AM_Yacht{i}", c, h, i)); w = bpy.data.objects.new(f"AM_YachtWake{i}", wk); col.objects.link(o); col.objects.link(w); out.append(o)
        def go(t, s, f, o=o, w=w, gap=gap, side=side, v=v, i=i):
            d = np.clip(134 - gap + v * (t - 19), 0, u[-1] - 1); p = np.array([np.interp(d, u, Q[:, j]) for j in (0, 1)]); q = np.array([np.interp(d + 1, u, Q[:, j]) for j in (0, 1)]) - p; q /= np.hypot(*q); p = p + side * np.array([q[1], -q[0]]); a = math.atan2(-q[0], q[1])
            o.location = (*p, .05 * math.sin(1.7 * t + i)); o.rotation_euler = (.02 * math.sin(1.3 * t + 2 * i), .20 + .025 * math.sin(.9 * t + i), a); w.location = (*p, 0); w.rotation_euler = (0, 0, a)
        A.hooks.append(go)
    return out


def dolphins(A):
    """A pod that crosses the bay below the parapet while the car runs along the straight; the open sea is in view from frame 520 to 735."""
    import heroes
    r = heroes.add_event("dolphins", bpy.data.collections["AM_Life"], anchor=dict(pos=(238.0, 352.0, .05), heading=-.55), t0=16.4, fps=30, frame_start=1, seed=1); print("dolphins", r["duration"], r["frames"], r["bounds"]); return []


# ------------------------------------------------------------------ road
def vintage(A):
    """A club outing: five old racers, nose to tail, come up the coast and meet the car at the corner."""
    import dress
    out = []
    for i, (ph, paint) in enumerate(((49.3, (.02, .10, .045)), (50.5, (.50, .47, .40)), (51.6, (.42, .015, .010)), (52.8, (.03, .09, .22)), (54.0, (.52, .34, .03)))):
        v = dress.Classic(bpy.data.collections["AM_Life"], paint, name=f"AM_Club{i}", seed=20 + i); A.oncoming(v, ph); out.append(v.root)
    return out


def coach(A):
    """A touring coach fills the other lane at the bend; the clip's own drive brakes and keeps right."""
    v = A.traffic.spawn("coach", name="AM_Coach", seed=6, lod=0, paint=(.60, .60, .57), dirt=.4); A.oncoming(v, 54.0, shift=-.12); return [v.root]


def lemons(A):
    """The three-wheeler comes down with a full bed, hits the seam in the road and loses some fruit, which bounces and rolls to the gutter."""
    v = A.traffic.spawn("three_wheeler", name="AM_LemonApe", seed=11, lod=0, paint=(.42, .50, .52), dirt=.5); ph = 51.0; A.oncoming(v, ph); surf = A.surf; g = np.random.default_rng(15); n = 46; TB = 22.7      # second of the bump; they meet at 25.5
    q0 = A.station(ph - TB) % surf.length; u0 = float(surf.lane_center("L1", q0)); sp = (A.station(ph - TB + .1) - A.station(ph - TB - .1)) / .2; rel = g.uniform(0, .55, n) ** 1.4; back = g.uniform(.0, .9, n) + .3; lat = g.normal(0, .32, n); vs = sp * g.uniform(.55, .95, n); vu = g.normal(-.35, .75, n); vz = g.uniform(1.2, 2.9, n); z0 = 1.05; r = .034
    m = simple("AM_Lemon", (.78, .52, .035), .42); a, b = 10, 7; th, ps = np.meshgrid(np.arange(a) * W / a, np.linspace(.03, np.pi - .03, b)); R = np.sin(ps); ball = np.stack([np.cos(th) * R * .92, np.sin(th) * R * .92, np.cos(ps) * 1.25 + .22 * np.sign(np.cos(ps)) * np.abs(np.cos(ps)) ** 9], -1).reshape(-1, 3) * r; f = [(y * a + x, y * a + (x + 1) % a, (y + 1) * a + (x + 1) % a, (y + 1) * a + x) for y in range(b - 1) for x in range(a)]
    N = len(ball); me = bpy.data.meshes.new("AM_LooseLemons"); me.from_pydata(np.zeros((N * n, 3)).tolist(), [], [tuple(q + i * N for q in k) for i in range(n) for k in f]); me.materials.append(m); me.shade_smooth(); o = bpy.data.objects.new("AM_LooseLemons", me); bpy.data.collections["AM_Life"].objects.link(o)
    def hop(tau, vz_):
        """height above the road and time spent, bounce by bounce"""
        z, w, left = z0, vz_, tau
        for _ in range(7):
            T = (w + math.sqrt(w * w + 19.62 * z)) / 9.81
            if left < T: return z + w * left - 4.905 * left * left
            left -= T; w = .42 * (9.81 * T - w); z = 0.0
        return 0.0
    def go(t, s, fr):
        out = []; o.hide_render = t < TB
        for i in range(n):
            tau = max(t - TB - rel[i], 0.0); k = 1.15 * (1 - math.exp(-tau / 1.15)); q = q0 + back[i] + sp * -min(max(t - TB, 0), rel[i]) * (1 if sp > 0 else 1) - vs[i] * k; u = float(np.clip(u0 + lat[i] + vu[i] * k * 1.3, -3.5, 3.3)); h = hop(tau, vz[i]) if t - TB > rel[i] else 1.05
            p = np.asarray(surf.point(q % surf.length, u)); an = (vs[i] * k) / r * .35 + i; e = i * 2.4; c, w = math.cos(an), math.sin(an); v_ = ball @ np.array([[c, 0, w], [0, 1, 0], [-w, 0, c]]).T; v_ = np.c_[v_[:, 0] * math.cos(e) - v_[:, 1] * math.sin(e), v_[:, 0] * math.sin(e) + v_[:, 1] * math.cos(e), v_[:, 2]]; out.append(v_ + p + [0, 0, r + max(h, 0)])
        me.vertices.foreach_set("co", np.concatenate(out).astype("f").ravel()); me.update()
    A.hooks.append(go); return [v.root]
