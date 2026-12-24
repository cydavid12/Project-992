"""Water surfaces: sea, fjord, lake, river, waterfall. Every motion closes after `loop` seconds, and on a repeated road lap
every wave also closes after one lap, so frame 0 and the last frame of a loop show the same water. See TERRAIN_API.md."""
import functools, math, zlib
import numpy as np
from terrain_core import TAU, fbm, perlin, polyline_query, rand2, resample, smooth
from terrain_mesh import Frame, MeshData, adaptive_grid

G = 9.81
SEA = ((25, .5), (60, 1), (150, 2), (400, 4), (1200, 8), (3000, 16), (1e9, 64))


def _spectrum(wind, wind_deg, loop, step, seed, n=72, lo=1.1):
    """Random directional sea (Pierson-Moskowitz shape). Periods divide `loop`; wavelengths along the lap divide the lap."""
    rng = np.random.default_rng(seed); wp = .877 * G / max(wind, .5); w0, w1 = .62 * wp, math.sqrt(TAU * G / lo)
    if w1 <= w0:
        w1 = 2 * w0
    edges = np.geomspace(w0, w1, n + 1); w = np.sqrt(edges[1:] * edges[:-1]); dw = np.diff(edges)
    S = 8.1e-3 * G ** 2 / w ** 5 * np.exp(-.74 * (G / (max(wind, .5) * w)) ** 4)
    amp = np.sqrt(2 * S * dw); w = np.maximum(1, np.round(w * loop / TAU)) * TAU / loop; k = w * w / G
    spread = np.radians(18 + 34 * smooth(0, 1.6, np.log(np.maximum(w / wp, 1)))); th = np.radians(wind_deg) + spread * rng.normal(size=n) * .9
    kx, ky = k * np.cos(th), k * np.sin(th)
    if step is not None:                                              # whole waves per lap; keep |k| so that the speed stays right
        L = np.hypot(*step); ux, uy = step[0] / L, step[1] / L; a = kx * ux + ky * uy; b = -kx * uy + ky * ux
        a2 = np.round(a * L / TAU) * TAU / L; a2 = np.where(np.abs(a2) > k, np.sign(a2) * np.floor(k * L / TAU) * TAU / L, a2)
        b = np.where(b < 0, -1, 1) * np.sqrt(np.maximum(k * k - a2 * a2, 0)); kx, ky = a2 * ux - b * uy, a2 * uy + b * ux
    return kx, ky, w, amp, rng.uniform(0, TAU, n)


class Water:
    """Base: a MeshData-like rest surface plus material clock."""
    loop = 60.0; kind = "ocean"; tint = None; step = None; laps = (-1, 2)

    def build(self, collection, name, t=0.0, material_=None):
        import bpy
        v, at = self.state(t); md = MeshData(v, self.faces, {**self.attrs, **at}, self.uv)
        ob = md.build(collection, name, material_ or material(self.kind, self.tint, self.step, self.loop), self.origin); self.tiles = [ob]
        for k in range(self.laps[0], self.laps[1] + 1) if self.step is not None else ():
            if k:
                o = bpy.data.objects.new(f"{name}_t{k}", ob.data); o.location = np.asarray(self.origin) + [*(np.asarray(self.step) * k), 0]; collection.objects.link(o)
        _LIVE[ob.name] = self; set_clock(ob, t, self.loop); return ob

    def update(self, ob, t):
        v, at = self.state(t); me = ob.data
        me.vertices.foreach_set("co", (v - self.origin).astype(np.float32).ravel())
        for n, a in at.items():
            me.attributes[n].data.foreach_set("value", a.astype(np.float32))
        me.update(); set_clock(ob, t, self.loop)

    def state(self, t):
        return self.verts, {}


class Ocean(Water):
    def __init__(self, size=(4000, 4000), center=(0, 0), level=0, wind=8, wind_deg=20, focus=None, land=None, seed=0, quality="draft",
                 loop=60, basin=None, kind="ocean", tint=None, band=None, laps=(-1, 2), origin=(0, 0, 0)):
        self.loop, self.kind, self.tint, self.level, self.laps, self.origin, self.wind = float(loop), kind, tint, level, laps, origin, wind
        self.step = None if land is None else land.step
        size = (size, size) if np.isscalar(size) else size; mul = 1 if quality == "final" else 2
        D, C = np.array([b[0] for b in SEA]), np.array([b[1] for b in SEA]) * mul
        if focus is None:
            focus = land._focus(None, None) if land is not None else [[*center]]
        foc = np.asarray(focus, float)[:, :2]; foc = np.r_[foc, foc + .01] if len(foc) == 1 else foc
        tg = lambda x, y, r: C[np.searchsorted(D, np.maximum(polyline_query(x, y, foc)[0] - r, 0))]

        def keep(x, y, r):                                              # drop cells that are dry all over
            if land is None:
                return np.ones(len(x), bool)
            g = np.min([land.ground(x + a * r, y + b * r) for a in (-1, -.5, 0, .5, 1) for b in (-1, -.5, 0, .5, 1)], axis=0); ok = g < level + .6
            return ok & basin(x, y, r) if basin else ok
        if self.step is not None:
            na = max(1, round(land.lap / 64)); root = land.lap / na; b = int(np.ceil((band or max(size) / 2) / root)); fr = land.fr
            a, c, cell, F = adaptive_grid(fr, 0, -b * root, root, na, 2 * b, tg, 7, True, keep)
        else:
            root = 64.0; fr = Frame(); a, c, cell, F = adaptive_grid(fr, center[0] - size[0] / 2, center[1] - size[1] / 2, root, int(np.ceil(size[0] / root)), int(np.ceil(size[1] / root)), tg, 7, keep=keep)
        x, y = fr.world(a, c); self.faces = F; self.uv = np.c_[x, y]; self.x, self.y, self.cell = x, y, cell
        bed = np.concatenate([land.height(x[i:i + 200000], y[i:i + 200000]) for i in range(0, len(x), 200000)]) if land is not None else np.full(len(x), level - 200.)
        depth = level - bed; self.depth = depth; self.wave = _spectrum(wind, wind_deg, self.loop, self.step, seed)
        self.damp = smooth(-.3, 1.0, depth) * (.25 + .75 * smooth(0, 9, depth))
        lam = TAU / np.hypot(*self.wave[:2]); self.lam = lam
        lost = sum((w / 1.0) ** 0 * (np.hypot(self.wave[0][i], self.wave[1][i]) * self.wave[3][i]) ** 2 * smooth(7, 3, lam[i] / cell) for i, w in enumerate(lam))
        self.attrs = {"depth": np.clip(depth, -5, 200), "lost": np.sqrt(np.clip(lost, 0, None)), "speed": np.zeros(len(x))}
        self.verts = np.c_[x, y, np.full(len(x), float(level))]

    def state(self, t):
        x, y = self.x, self.y; kx, ky, w, A, ph = self.wave; ph0 = -w * (t % self.loop) + ph
        dx, dy, dz, J = (np.zeros(len(x)) for _ in range(4)); Q = .72
        for i in np.argsort(-self.lam):
            f = smooth(3, 7, self.lam[i] / self.cell); m = np.flatnonzero(f > .002)
            if not len(m) or A[i] < 1e-5:
                continue
            p = kx[i] * x[m] + ky[i] * y[m] + ph0[i]; a = A[i] * f[m]; s, c = np.sin(p), np.cos(p); K = math.hypot(kx[i], ky[i]) + 1e-12
            dz[m] += a * c; dx[m] -= Q * a * s * kx[i] / K; dy[m] -= Q * a * s * ky[i] / K; J[m] += Q * a * K * c
        d = self.damp; v = np.c_[x + d * dx, y + d * dy, self.level + d * dz]
        lim = .30 + .02 * max(0, 12 - self.wind)
        return v, {"foam": smooth(lim, lim + .35, J * d) * smooth(6.5, 10, self.wind), "rise": d * dz}


def ocean(size=(4000, 4000), center=(0, 0), level=0, wind=8, wind_deg=20, focus=None, land=None, seed=0, quality="draft", loop=60, **k):
    return Ocean(size, center, level, wind, wind_deg, focus, land, seed, quality, loop, **k)


def lake(land, level, center, radius=2000, wind=2, cell=12.0, **k):
    """Only the basin connected to `center` at this level."""
    n = int(2 * radius / cell); gx = center[0] - radius + (np.arange(n) + .5) * cell; gy = center[1] - radius + (np.arange(n) + .5) * cell
    X, Y = np.meshgrid(gx, gy); under = land.ground(X, Y) < level; seed = np.zeros_like(under); i, j = int(n / 2), int(n / 2)
    if not under[j, i]:
        raise ValueError("lake centre lies above the given level")
    seed[j, i] = True; cnt = 0
    while cnt != seed.sum():
        cnt = seed.sum()
        for ax in (0, 1):                                               # sweep fill along rows, then columns
            for rev in (1, -1):
                s = np.moveaxis(seed, ax, 0)[::rev]; u = np.moveaxis(under, ax, 0)[::rev]
                for q in range(1, n):
                    s[q] |= s[q - 1] & u[q]
    if seed[0].any() or seed[-1].any() or seed[:, 0].any() or seed[:, -1].any():
        raise ValueError("water at this level runs out of the search radius; lower the level or raise radius")

    def basin(x, y, r):
        a0, a1 = (np.clip(((x + s * r - center[0] + radius) / cell).astype(int), 0, n) for s in (-1, 1)); b0, b1 = (np.clip(((y + s * r - center[1] + radius) / cell).astype(int), 0, n) for s in (-1, 1))
        I = np.pad(seed.astype(int).cumsum(0).cumsum(1), ((1, 0), (1, 0))); a1, b1 = np.minimum(a1 + 1, n), np.minimum(b1 + 1, n)
        return I[b1, a1] - I[b0, a1] - I[b1, a0] + I[b0, a0] > 0
    k.setdefault("kind", "lake")
    return Ocean((2 * radius, 2 * radius), center, level, wind, land=land, basin=basin, **k)


class River(Water):
    kind = "river"

    def __init__(self, points, half_width=8, land=None, rapids=None, seed=0, loop=60, tint=None, cell=.6, origin=(0, 0, 0), step=None, laps=(-1, 2)):
        """`points` carry the water surface. On a lap pass one lap of the river and step=land.step."""
        self.loop, self.tint, self.origin, self.step, self.laps, self.seed = float(loop), tint, origin, step, laps, seed
        p, s = resample(points, cell); t = np.gradient(p[:, :2], axis=0)
        if step is not None:
            t[0] = t[-1] = p[1, :2] - p[0, :2] + p[-1, :2] - p[-2, :2]
        t /= np.linalg.norm(t, axis=1, keepdims=True); nor = np.c_[t[:, 1], -t[:, 0]]
        W = half_width * 1.35; m = int(2 * W / cell) + 1; u = np.linspace(-W, W, m); fall = np.gradient(-p[:, 2], s)
        fall = np.convolve(np.pad(fall, 10, mode="edge"), np.ones(21) / 21, "valid")
        rp = smooth(.012, .06, fall) if rapids is None else np.interp(s, np.linspace(0, s[-1], len(rapids)), rapids)
        S, U = np.meshgrid(s, u, indexing="ij"); x = p[:, None, 0] + nor[:, :1] * u; y = p[:, None, 1] + nor[:, 1:] * u; self.L = s[-1]
        self.S, self.U = S.ravel(), U.ravel(); z = np.repeat(p[:, 2], m); self.verts = np.c_[x.ravel(), y.ravel(), z]
        depth = z - land.height(x.ravel(), y.ravel()) if land is not None else 1.6 * (1 - (self.U / half_width) ** 2)
        self.rap = np.repeat(rp, m); prof = np.clip(1 - (self.U / (1.15 * half_width)) ** 2, .05, 1)
        n = len(s); i, j = (q.ravel() for q in np.meshgrid(np.arange(n - 1), np.arange(m - 1), indexing="ij"))
        self.faces = [np.stack([i * m + j, i * m + j + 1, (i + 1) * m + j + 1, (i + 1) * m + j], 1)[:, ::-1]]; self.uv = np.c_[self.U, self.S]; self.prof = prof
        self.attrs = {"depth": np.clip(depth, -2, 20), "lost": .05 + .22 * self.rap, "speed": prof * (1 + 2.6 * self.rap)}

    def state(self, t):
        z = np.zeros(len(self.S)); q = max(1, round(self.L / 40)) * TAU / self.L; a = self.S * q; R = self.L / TAU / max(1, round(self.L / 40)); f = 0
        for i, (wl, A, spd) in enumerate(((5.2, .16, .7), (2.3, .085, .45), (1.25, .035, .3))):       # standing waves that breathe over the rocks
            n = max(1, round(self.L / wl)); c = max(1, round(self.loop * spd / wl)); th = rand2(np.floor(self.U / 1.7), i, self.seed) * TAU
            z += A * np.sin(TAU * n * self.S / self.L + .8 * perlin(self.U / 1.9, 0 * a + i, self.seed) * 3 - .0 * th) * (1 + .45 * np.sin(TAU * c * (t % self.loop) / self.loop + 2.2 * perlin(self.U / 2.2, np.cos(a) * 3, self.seed + i) * 3))
        d = self.rap * np.clip(self.attrs["depth"] / .5, 0, 1); v = self.verts.copy(); v[:, 2] += z * d
        return v, {"foam": np.clip(self.rap * smooth(-.06, .22, z) * 1.1, 0, 1) * (self.attrs["depth"] > 0), "rise": z * d}


def river(points, half_width=8, land=None, rapids=None, seed=0, **k):
    return River(points, half_width, land, rapids, seed, **k)


class Waterfall(Water):
    kind = "fall"

    def __init__(self, top, direction_deg, height, width=12, speed=3, strands=7, seed=0, loop=60, origin=(0, 0, 0)):
        self.loop, self.origin, self.h, self.top, self.w, self.v0 = float(loop), origin, height, np.asarray(top, float), width, speed
        a = np.radians(direction_deg); self.dir, self.side = np.array([math.cos(a), math.sin(a)]), np.array([-math.sin(a), math.cos(a)]); self.seed = seed
        V, F, U, A = [], [], [], []; T = math.sqrt(2 * height / G); rng = np.random.default_rng(seed)
        for k in range(strands + 1):                                     # one thin veil plus separate ropes in front of it
            c, w = (0, width / 2) if k == 0 else (rng.uniform(-.42, .42) * width, width / strands * rng.uniform(.5, 1.2)); m, n = max(5, int(2 * w / .35)), 90
            u, q = np.meshgrid(np.linspace(-1, 1, m), np.linspace(0, 1, n)); tt = T * q; drop = .5 * G * tt ** 2
            out = speed * tt * (1 + (.10 * rng.uniform(-1, 1) if k else -.06)) + .35 * perlin(u * w / 1.4 + 9 * k, drop / 9, seed + k) * smooth(0, .3, q) + (.15 * k / strands)
            across = c + u * w * (1 + .18 * q) + .4 * perlin(drop / 7, 0 * u + k, seed + 40) * q
            o = len(V) and sum(map(len, V)); V.append(np.c_[(self.top[0] + out * self.dir[0] + across * self.side[0]).ravel(), (self.top[1] + out * self.dir[1] + across * self.side[1]).ravel(), (self.top[2] - drop).ravel()])
            i, j = (z.ravel() for z in np.meshgrid(np.arange(n - 1), np.arange(m - 1), indexing="ij")); F.append(np.stack([i * m + j, i * m + j + 1, (i + 1) * m + j + 1, (i + 1) * m + j], 1) + o)
            U.append(np.c_[(across + 31 * k).ravel(), (T * q).ravel()]); A.append(np.c_[(1 - np.abs(u) ** 3).ravel(), q.ravel()])
        self.verts = np.concatenate(V); self.faces = [np.concatenate(F)]; self.uv = np.concatenate(U); A = np.concatenate(A)
        self.attrs = {"edge": A[:, 0], "fallen": A[:, 1]}; self.T = T

    def mist_points(self, n):
        r = np.random.default_rng(self.seed + 5); c = self.top[:2] + self.dir * self.v0 * self.T
        p = c + self.side * r.uniform(-.6, .6, (n, 1)) * self.w + self.dir * r.normal(0, .12 * self.w, (n, 1)); return np.c_[p, self.top[2] - self.h + r.exponential(.05 * self.h, n)]


def waterfall(top, direction_deg, height, width=12, speed=3, strands=7, seed=0, **k):
    return Waterfall(top, direction_deg, height, width, speed, strands, seed, **k)


def wetness(land, level, reach=1.5):
    land.wet.append((level, reach)); return land


# ------------------------------------------------------------------ clock
_LIVE = {}


def set_clock(ob, t, loop):
    for s in ob.material_slots:
        n = s.material and s.material.node_tree.nodes.get("Clock")
        if n:
            n.outputs[0].default_value = (t % loop) / loop


def animate(ob, fps=30):
    """Moves mesh and shader with the frame number (frame 0 = second 0). Needs the handler registered in the rendering process."""
    import bpy
    w = _LIVE[ob.name]; nm = ob.name

    @bpy.app.handlers.persistent
    def step(scene, *_):
        o = bpy.data.objects.get(nm)
        if o:
            w.update(o, scene.frame_current / fps)
    bpy.app.handlers.frame_change_pre.append(step); step(bpy.context.scene); return step


# ------------------------------------------------------------------ material
TINT = {"ocean": (.004, .030, .040), "tropical": (.010, .165, .185), "lake": (.010, .040, .036), "glacial": (.045, .170, .180), "river": (.018, .042, .034), "fjord": (.004, .021, .024), "fall": (.8, .86, .9)}
CLEAR = {"ocean": .30, "tropical": .11, "lake": .35, "glacial": 1.6, "river": .8, "fjord": .32}


def material(kind="ocean", tint=None, step=None, loop=60.0):
    import bpy
    from terrain_mat import NT, Coords
    key = f"{tint}{None if step is None else [round(float(q), 3) for q in step]}{loop}"; name = f"P992_Water_{kind}" + ("" if key == "NoneNone60.0" else f"_{zlib.crc32(key.encode()):08x}")
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    mat = bpy.data.materials.new(name); mat.use_nodes = True; tr = mat.node_tree; tr.nodes.clear(); nt = NT(tr)
    ck = nt("ShaderNodeValue", None); ck.name = "Clock"; clock = ck.outputs[0]; out = nt("ShaderNodeOutputMaterial", None)

    def flowing(vec, vel, wl, seconds, detail=2.0, seed=0.0):
        """Noise carried by vel. Two copies restart in turn while invisible; restarts divide the loop, so it closes."""
        n = max(1, round(loop / seconds)); val = 0; ws = 0
        for i in (0, .5):
            f = nt.m("FRACT", nt.add(nt.mul(clock, n), i)); w = nt.m("SINE", nt.mul(f, math.pi)); adv = nt.mul(nt.sub(f, .5), loop / n)
            v = nt.v("SUBTRACT", vec, nt.scale(vel, adv)); q = nt("ShaderNodeTexNoise", 0, dict(noise_dimensions="4D"), Vector=nt.scale(v, 1 / wl), W=seed + 11 * i, Scale=1.0, Detail=detail, Roughness=.55)
            val = nt.add(val, nt.mul(nt.sub(q, .5), w)); ws = nt.add(ws, nt.mul(w, w))
        return nt.m("DIVIDE", val, nt.m("SQRT", ws))
    uv = nt("ShaderNodeUVMap", 0)
    if kind == "fall":
        sp = nt("ShaderNodeSeparateXYZ", None, None, _0=uv); u, q = sp.outputs[0], sp.outputs[1]
        # t_fall - time moves with the water. A whole number of patterns per loop keeps it closed.
        a = nt.mul(nt.sub(nt.mul(clock, loop), q), math.tau / loop); R = loop / math.tau

        def n(su, st, w, d=4):
            return nt("ShaderNodeTexNoise", 0, dict(noise_dimensions="4D"), Vector=nt("ShaderNodeCombineXYZ", 0, None, _0=nt.mul(nt.m("COSINE", a), R * st), _1=nt.mul(nt.m("SINE", a), R * st), _2=nt.mul(u, su)), W=w, Scale=1.0, Detail=d, Roughness=.62)
        e, fallen = nt.attr("edge"), nt.attr("fallen"); den = nt.add(nt.mul(n(2.6, 2.4, 1), .55), nt.mul(n(9, 5.5, 5), .45))
        al = nt.mul(nt.ramp(nt.sub(den, nt.mul(fallen, .05)), .40, .60), nt.ramp(e, 0, .7)); al = nt.m("MAXIMUM", al, nt.ramp(fallen, .12, 0, 0, .8))
        d = nt("ShaderNodeBsdfDiffuse", 0, None, Color=TINT["fall"]); l = nt("ShaderNodeBsdfTranslucent", 0, None, Color=TINT["fall"]); s = nt("ShaderNodeMixShader", 0, None, _0=.45, _1=d, _2=l)
        nt.set(out.inputs[0], nt("ShaderNodeMixShader", 0, None, _0=al, _1=nt("ShaderNodeBsdfTransparent", 0), _2=s)); return mat
    C = Coords(nt, step); depth, lost, foam, speed = (nt.attr(k) for k in ("depth", "lost", "foam", "speed")); dist = nt("ShaderNodeCameraData", 2)
    calm = kind in ("lake", "glacial", "fjord")
    if kind == "river":
        L = None; vec = uv; vel = nt("ShaderNodeCombineXYZ", 0, None, _1=nt.mul(speed, 1.1)); r1 = flowing(vec, vel, .9, 4, 4, 1); r2 = flowing(vec, vel, .22, 2, 3, 2); patch = flowing(vec, vel, 5, 7.5, 2, 3)
        rip = nt.add(nt.mul(r1, .10), nt.mul(r2, .030)); foamn = nt.add(r1, nt.mul(r2, .8)); shore = nt.ramp(depth, .10, .0)
    else:
        vec = C.cyl if step is not None else C.p; vel = (.35, .5, .3) if step is not None else (.45, .3, .0)
        r1, r2 = flowing(vec, vel, 1.5, 6, 3, 1), flowing(vec, tuple(-.5 * q for q in vel), .31, 3, 3, 2); patch = flowing(vec, vel, 130, 30, 3, 3)
        amp = nt.ramp(patch, -.16, .18, .22, 1.0) if calm else nt.ramp(patch, -.2, .2, .7, 1.1)
        rip = nt.mul(nt.add(nt.mul(r1, .10 if not calm else .055), nt.mul(r2, .022)), nt.mul(amp, nt.ramp(dist, 40, 900, 1, .25)))
        foamn = nt.add(flowing(vec, vel, .75, 7.5, 5, 4), nt.mul(flowing(vec, vel, 4.5, 10, 3, 5), .7))
        # swash: the foam line runs in and out a whole number of times per loop, out of step along the shore
        ph = nt("ShaderNodeTexNoise", 0, dict(noise_dimensions="4D"), Vector=nt.scale(vec, 1 / 28), W=9.0, Scale=1.0, Detail=1.0)
        sw = nt.m("SINE", nt.add(nt.mul(clock, math.tau * round(loop / (7.5 if not calm else 5))), nt.mul(ph, 25))); reach = (.16, .42) if calm else (.75, 1.7)
        shore = nt.ramp(nt.sub(depth, nt.mul(sw, reach[0] * .55)), reach[1], .02); shore = nt.mul(shore, .30 if calm else 1.0)
    F = nt.m("MAXIMUM", nt.mul(foam, 1.0), shore); F = nt.mul(nt.ramp(nt.add(nt.mul(foamn, 1.5), nt.mul(F, .50)), .14, .62), nt.ramp(F, 0, .3))
    body = tint or TINT[kind]
    k = nt.m("EXPONENT", nt.mul(nt.m("MAXIMUM", depth, 0.0), -CLEAR.get(kind, .4)))
    path = nt.m("EXPONENT", nt.mul(nt.m("MAXIMUM", depth, 0.0), -3.0 * CLEAR.get(kind, .4)))
    shallow = tuple(min(q * 2.2 + .012, .6) for q in body); c = nt.col(k, body, shallow)
    c = nt.scale(c, nt.ramp(nt.attr("rise"), -1.2, 1.6, .75, 1.7))
    rough = nt.m("SQRT", nt.add(.0009, nt.mul(nt.mul(lost, lost), .55))); rough = nt.m("MINIMUM", nt.m("SQRT", rough), .32)
    if calm:
        rough = nt.add(rough, nt.ramp(patch, -.05, .2, 0, .07))
    b = nt("ShaderNodeBump", 0, None, Strength=1.0, Distance=1.0, Height=rip)
    bs = nt("ShaderNodeBsdfPrincipled", None, None, Base_Color=c, Roughness=rough, IOR=1.333, Normal=b)
    seen = nt("ShaderNodeMixShader", 0, None, _0=nt("ShaderNodeFresnel", 0, None, IOR=1.333, Normal=b), _1=nt("ShaderNodeBsdfTransparent", 0, None, Color=(.80, .93, .90)), _2=nt("ShaderNodeBsdfGlossy", 0, None, Color=(1, 1, 1), Roughness=rough, Normal=b))
    s = nt("ShaderNodeMixShader", 0, None, _0=path, _1=bs.outputs[0], _2=seen)
    fo = nt("ShaderNodeBsdfDiffuse", 0, None, Color=(.74, .78, .79), Normal=nt("ShaderNodeBump", 0, None, Strength=.6, Distance=.12, Height=foamn))
    nt.set(out.inputs[0], nt("ShaderNodeMixShader", 0, None, _0=nt.mul(F, .88), _1=s, _2=fo)); return mat
