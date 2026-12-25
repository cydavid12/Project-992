"""Everything around the car on the Miami lap: land, water with the boat's wake, plants, port, skyline and traffic. One lap is modelled and repeated."""
import math, os, sys, time
import bpy
import numpy as np

import lap, geo, street  # noqa: E402  (lap puts World and Motion on the path)
import apply as motion_apply, road, road_build, sky_blender, terrain as T, terrain_mat, vegetation as veg, water as W, buildings as B, traffic  # noqa: E402
from terrain_mesh import Frame, MeshData
from terrain_core import fbm, perlin, polyline_query

LAP, E = lap.LAP, lap.ease
MO, EX, B0, B1 = lap.MOUTH, lap.EXIT, lap.BR0, lap.BR1
wrap = lambda a, p: (np.asarray(a) + p / 2) % p - p / 2
FR = np.arange(-1, 1804)                                         # clip frames that carry keys


class Land:
    """The causeway as an exact function, in the form World/water.py expects of a terrain."""
    EDGE_R, EDGE_L = 9.45, -28.8                                 # outer verge edges of the two carriageways
    MED = (-11.75, -7.65)

    def __init__(self):
        st = np.array([lap.AX[1][-1], lap.AX[2][-1]]); self.step = st; self.lap = float(np.hypot(*st)); self.fr = Frame((0, 0), math.atan2(st[1], st[0]))
        self.dir = st / self.lap

    def axis(self, s):
        k = np.floor(np.asarray(s, float) / LAP); q = s - k * LAP
        x, y, h = (np.interp(q, lap.AX[0], a) for a in lap.AX[1:]); return x + k * self.step[0], y + k * self.step[1], h

    def su(self, x, y):
        s = (x * self.dir[0] + y * self.dir[1]) * LAP / self.lap
        for _ in range(9):
            cx, cy, h = self.axis(s); s = s + .9 * ((y - cy) * np.cos(h) - (x - cx) * np.sin(h))
        cx, cy, h = self.axis(s); return s, (x - cx) * np.cos(h) + (y - cy) * np.sin(h)

    def shore(self, s):
        """Land edges (right, left) as offsets."""
        q = np.mod(s, LAP); isle = E(20, 100, q) - E(290, 400, q); a = q / LAP * math.tau
        w = 2.6 * np.sin(5 * a + 1) + 1.7 * np.sin(11 * a) + 1.2 * np.sin(23 * a + 2)
        blv = E(lap.EXIT - 10, lap.EXIT + 12, q) - E(lap.BR0 - 12, lap.BR0 + 6, q); return 21.5 + w + 20 * isle * (1 - blv) + 66 * blv, -(37 + 1.3 * w + 24 * isle)

    def profile(self, s, u, side=0):
        """Height at (s, u). side -1/+1 picks the value just before or after a tunnel mouth."""
        q = np.mod(s, LAP); z0 = lap.zc(q); R, L = self.shore(q)
        out = np.maximum(u - self.EDGE_R, self.EDGE_L - u); med = np.minimum(u - self.MED[0], self.MED[1] - u)
        n = .22 * perlin(u / 9, 0 * u, 3) * np.sin(q / LAP * math.tau * 9) + .10 * np.sin(q / LAP * math.tau * 61 + u * .5) * np.sin(u * .43 + 1)
        flat = z0 - .10 + (.16 + n) * E(.3, 3, out) + .10 * E(0, .5, med)
        flat = np.where((out < -.35) & (med < -.05), z0 - .45, flat)
        yard = (q > lap.BLV0 - 8) & (q < lap.BLV1 + 26) & (u > 9.75) & (u < 90); flat = np.where(yard, z0 - .34 - .02 * (u > 46), flat)
        inside = (q > MO) & (q < EX) if side == 0 else ((q >= MO) & (q <= EX) if side > 0 else (q > MO) & (q < EX))
        away = np.maximum(np.maximum(MO - q, q - EX), 0)
        top = lap.Z0 + 7.2 + .5 * n - np.maximum(away - 3, 0) * .42 - np.maximum(np.maximum(u - 17, -36 - u), 0) * .45
        mound = np.maximum(top, flat)
        cut = np.minimum(mound, flat + np.maximum(np.maximum(out - 1.2, 0) * .72, 0))
        z = np.where(inside, mound, cut)
        d = np.maximum(u - R, L - u)                             # beyond the shore line: slope to the bay floor
        bank = z - np.maximum(d, 0) / 1.7; bed = -2.4 - .11 * np.maximum(d - 9, 0); bed = np.maximum(bed, -9)
        z = np.where(d > 0, np.maximum(np.minimum(z, bank), bed), z)
        br = E(B0 + 1, B0 + 13, q) - E(B1 - 13, B1 - 1, q)         # the channel under the bridge
        near = np.abs(np.minimum(q - B0, B1 - q)); floor = np.where((q > B0) & (q < B1), z0 - 2.6 - near / 1.5, z)
        return np.where((q > B0) & (q < B1), np.maximum(np.minimum(z, floor), -7.5 + 0 * br), z)

    def height(self, x, y):
        x, y = np.asarray(x, float), np.asarray(y, float); a, b = self.fr.local(x, y); z = np.full(x.shape, -9.0); m = np.abs(b) < 135
        if m.any():
            s, u = self.su(x[m], y[m]); z[m] = self.profile(s, u)
        for i in range(-1, 2):
            for (a0, a1, b0, b1, h) in ISLES:
                d = np.maximum(np.abs(a + i * self.lap - (a0 + a1) / 2) - (a1 - a0) / 2, np.abs(b - (b0 + b1) / 2) - (b1 - b0) / 2)
            m = d < 3
        aa = np.mod(a, self.lap)
        for a0, a1, b0, b1, h in ISLES:
            d = np.hypot(np.maximum(np.abs(aa - (a0 + a1) / 2) - (a1 - a0) / 2, 0), np.maximum(np.abs(b - (b0 + b1) / 2) - (b1 - b0) / 2, 0)); z = np.where(d <= 0, h, np.where(d < 14, np.maximum(z, -3.2 - .4 * d), z))
        return z

    ground = height

    def _focus(self, *_):
        s = np.arange(-LAP * 1.2, LAP * 2.2, 12.0); return np.stack(self.axis(s)[:2], 1)


# seawalled islands, in the lap frame: along, along, left, left, height. The first two carry houses, the last is the port quay.
ISLES = ((40, 330, 175, 262, 1.7), (430, 790, 205, 300, 1.7), (0, 840.073, -640, -262, 2.7))


class Bay(W.Ocean):
    """Ocean plus the speedboat's wake: turbulent wash, two diverging crests with breaking tips, and the hull's own hole in the water."""
    boat = None

    def state(self, t):
        v, at = super().state(t)
        if self.boat is None:
            return v, at
        foam, dz = at["foam"].copy(), np.zeros(len(v))
        P, st, V = self.boat["path"], self.boat["st"], self.boat["v"]
        for shift, k in ((0, 0), (0, 1), (60., 0), (60., 1)):       # the run outlasts the loop, so its second minute is laid over the first
            tt = t % 60 + shift - self.boat["t0"]
            if tt <= 0:
                continue
            x, y = self.x + k * self.step[0], self.y + k * self.step[1]; near = np.flatnonzero(self.boat["near"][k])
            if not len(near):
                continue
            a = V * tt - self.boat["s"][k]; c = self.boat["c"][k]; ok = (a > -9) & (a < V * tt) & (a < 420); m = near[ok]; a, c = a[ok], c[ok]
            if not len(m):
                continue
            ac = np.abs(c); age = np.maximum(a, 0) / V
            fade = np.exp(-age / 9) * E(-6, 1, a)
            w = 1.1 + .055 * np.minimum(np.maximum(a, 0), 60) ** .95; wash = np.exp(-(ac / w) ** 2) * np.exp(-age / 6.5) * E(-3.5, 1.5, a)
            edge = np.maximum(a + 2.5, 0) * .30; amp = .46 / np.sqrt(1 + edge / 5) * fade; q = ac - edge; lam = 3.4 + edge * .05
            crest = np.exp(-(q / (lam * .8)) ** 2) * np.cos(math.tau * q / lam)
            inner = .10 * np.exp(-age / 7) * np.cos(math.tau * np.maximum(a, 0) / 21) * np.exp(-(ac / (3 + edge)) ** 2) * E(3, 14, a)
            dz[m] += amp * crest + inner - .22 * np.exp(-(ac / 1.3) ** 2 - ((a + 0) / 4.0) ** 2)
            tip = np.exp(-(q / .9) ** 2) * np.exp(-age / 2.6) * .85
            foam[m] = np.maximum(foam[m], np.clip(wash * 1.05 + tip, 0, 1))
        v = v.copy(); v[:, 2] += dz; at["foam"] = foam; return v, at


def key(ob, values, path, frames=FR):
    motion_apply._key(ob, ob.name[:40], np.asarray(frames, float) + 1, values, path)


def keyhide(ob, hidden):
    """Constant steps on hide_render for each clip frame."""
    h = np.asarray(hidden, bool); i = np.r_[0, np.flatnonzero(np.diff(h.astype(int))) + 1]
    for o in (ob, *ob.children_recursive):
        for k in i:
            o.hide_render = bool(h[k]); o.keyframe_insert("hide_render", frame=float(FR[k] + 1))


def solid_isle(name, spec, land, mats, col, top):
    a0, a1, b0, b1, h = spec; g = geo.Geo(); r = min(26, (b1 - b0) * .3) if a1 - a0 < 900 else 0.01
    ring = []
    for ca, cb, t0 in ((a1 - r, b1 - r, 0), (a0 + r, b1 - r, 90), (a0 + r, b0 + r, 180), (a1 - r, b0 + r, 270)):
        for t in np.radians(np.linspace(t0, t0 + 90, 9)):
            ring.append((ca + r * math.cos(t), cb + r * math.sin(t)))
    ring = np.array(ring); c = ring.mean(0)
    sc = lambda k, z: np.c_[c + (ring - c) * (1 - k / np.linalg.norm(ring - c, axis=1)[:, None]), np.full(len(ring), z)]
    P = np.stack([sc(0, -3), sc(0, h + .12), sc(.05, h + .17), sc(.55, h + .17), sc(.6, h + .02)]); g.grid(P, "concrete", True)
    g.add(sc(.6, h + .02), [tuple(range(len(ring)))], top)
    me = g.mesh(name, mats); ob = bpy.data.objects.new(name, me); ob.rotation_euler.z = math.atan2(land.step[1], land.step[0]); col.objects.link(ob); return ob


class Place:
    def __init__(self, clip, ego, quality, meta=None):
        """ego: dict of the loop's s and u per clip frame."""
        self.meta = meta; self.clip, self.q, self.land, self.mats = clip, quality, Land(), geo.materials()
        sc = bpy.context.scene; self.root = bpy.data.collections.new("MIA"); sc.collection.children.link(self.root)
        self.one = bpy.data.collections.new("MIA_Lap")            # one lap, shown through instances
        self.near = bpy.data.collections.new("MIA_Near")          # its small things (lawn, people, litter), shown only for this lap and the next
        self.surf = lap.surfaces(); self.ego = ego; self.moving, self.kits = [], []
        s = np.arange(-LAP, 2 * LAP, 6.0); x, y, _ = self.land.axis(s); self.cam_path = np.c_[x, y, lap.zc(s) + 1.5]
        skip = set(filter(None, os.environ.get("MIA_SKIP", "").split(",")))   # review only: leave parts out to look at one thing quickly
        self.FR, self.key, self.keyhide, self.moving_brakes = FR, key, keyhide, []
        for part in ("roads", "ground", "wear", "boulevard", "plants", "furniture", "signals", "signs", "path", "port", "homes", "skyline", "sea", "traffic", "boats"):
            t0 = time.time()
            if part not in skip:
                getattr(self, part)()
            if os.environ.get("MIA_TIME"):
                print("PART %-10s %.1f s" % (part, time.time() - t0), flush=True)
        for k in range(-1, 3):
            o = bpy.data.objects.new("MIA_Lap_%d" % k, None); o.instance_type = "COLLECTION"; o.instance_collection = self.one
            o.location = (*(self.land.step * k), 0); self.root.objects.link(o)
        for k in (0, 1):
            o = bpy.data.objects.new("MIA_Near_%d" % k, None); o.instance_type = "COLLECTION"; o.instance_collection = self.near; o.location = (*(self.land.step * k), 0); self.root.objects.link(o)

    # ---------------------------------------------------------------- road and land
    def roads(self):
        tone = (.128, .40, .84, .0095)                            # years of sun: grey binder, bright shell-stone aggregate; the bridge deck is concrete
        pales = [street.bleach(road_build.asphalt("W992_AsphaltSunBleached_%d" % i, tone), *((B0, B1) if i == 0 else (LAP - B1, LAP - B0))) for i in (0, 1)]; pale = pales[0]
        import tunnel_build as TB, tunnel_theme as TT
        from mathutils import Matrix
        for i in (0, 1):
            TB.SWAP["AsphaltSunBleached_%d" % i] = "TL_Road"
        for i, s in enumerate(self.surf):
            t = s.seg.tunnels[0]; t["style"] = "themed"
            out = road_build.build_road(s, quality=self.q, s_range=(-130, LAP * 2.1) if i == 0 else (-LAP * 1.1, LAP + 130), collection=self.root, materials=TB.Lookup({"AsphaltWorn": pales[i]}))
            TB.light_road(s, out)
            for k in (0, 1):                                      # lamps of this lap's tunnel and the next one's
                if k == 0 and i == 0 and self.clip != "loop":
                    continue                                      # the link tunnel brings its own
                TB.add_lights(TT.lights(s, t, 0, s.length), "MIA_T%d%d" % (i, k), self.root, T=Matrix.Translation((self.land.step * k * (1 if i == 0 else 1)).tolist() + [0.]))
        if self.clip != "loop":
            self.link_tunnel(pale)

    def link_tunnel(self, pale):
        """Swap the loop's own tunnel for the themed link tunnel (Elysium in, Dubai out) under the car's branch."""
        import tunnel_build as TB
        dep = self.clip == "departure"; size = LAP / 9
        for o in [o for o in self.root.objects if o.name.startswith("W992_mia-ego_")]:
            n = o.name[len("W992_mia-ego_"):]; lap0 = "_t" not in n; tail = n.split("_")[-1]; a = float(tail) if tail.isdigit() else None
            if n.startswith("Bridge"):
                continue
            if n.startswith("Tunnel") and (a is None or not n.startswith("Tunnel_")):
                q, _ = self.land.su(np.array([o.matrix_world.translation.x]), np.array([o.matrix_world.translation.y]))
                if MO - 3 < q[0] < EX + 3:
                    bpy.data.objects.remove(o)
            elif lap0 and a is not None and a + size > MO + 1 and a < EX - 1:
                if n.startswith("Tunnel_") or not a < (MO if dep else EX) < a + size:
                    bpy.data.objects.remove(o)
        segs, e = lap.link(self.meta, self.clip); sf = segs[0][0]
        self.link = TB.build_link(sf, origin=(0, 0, .012), collection=self.root, materials={"AsphaltWorn": pale}, quality=self.q)

    def ground(self):
        L = self.land; e = 1e-3; s = np.r_[np.arange(0, MO - .5, 2.), MO - e, MO + e, np.arange(MO + 2, EX - .5, 2.), EX - e, EX + e, np.arange(EX + 2, LAP - .5, 2.), LAP]
        u = np.r_[-130, -110, -95, -85, -78, -72, np.arange(-68, -30, 1.5), np.arange(-30, -28, .35), -24, -18, np.arange(-12.2, -7.2, .35), -4, 0, 4, 8, np.arange(9, 13, .4), np.arange(13, 48, 1.3), 52, 58, 64, 70, 76, 80, 84, 88, 92, 98, 106, 118, 130]
        SS, U = np.meshgrid(s, u, indexing="ij"); z = L.profile(SS, U); cx, cy, h = L.axis(np.minimum(SS, LAP)); h = np.where(SS >= LAP, lap.AX[3][-1], h)
        cx = np.where(SS >= LAP, L.step[0], cx); cy = np.where(SS >= LAP, L.step[1], cy); X, Y = cx + U * np.cos(h), cy + U * np.sin(h)
        n, m = SS.shape; i, j = (q.ravel() for q in np.meshgrid(np.arange(n - 1), np.arange(m - 1), indexing="ij"))
        keep = np.abs(s[i + 1] - s[i]) > .01; i, j = i[keep], j[keep]; F = np.stack([i * m + j, i * m + j + 1, (i + 1) * m + j + 1, (i + 1) * m + j], 1)
        gz = np.hypot(np.gradient(z, axis=1) / np.gradient(U, axis=1), 0); R, Lf = L.shore(SS); d = np.maximum(U - R, Lf - U); rock = np.clip(E(-.6, 1.2, d) * E(4.2, 2.2, z), 0, 1)
        out = np.maximum(U - L.EDGE_R, L.EDGE_L - U); a = SS / LAP * math.tau
        sand = np.clip(np.where(SS > LAP - 1e-6, self.bare(0 * SS, U), self.bare(SS, U)) * .78 * (1 - rock) + E(1.6, .2, out) * (out > -.5) * .8 * (1 - rock), 0, 1)
        at = dict(rock=rock, sand=sand, grass=(1 - rock) * (1 - sand), scree=0 * z, snow=0 * z, moss=0 * z, wet=.5 * E(.9, .1, z), retaining=0 * z, road_d=np.maximum(out, 0))
        for k in ("rock", "sand", "grass"):
            at[k] = at[k] * (1 - at["wet"])
        MeshData(np.c_[X.ravel(), Y.ravel(), z.ravel()], F, {k: v.ravel() for k, v in at.items()}, np.c_[X.ravel(), Y.ravel()]).build(self.one, "MIA_Land", street.sunburnt(T.material("tropical", L.step)))
        # rip-rap along both shores
        rng = np.random.default_rng(12); protos = [T.boulder(1., 40 + k, 1, .8) for k in range(7)]; parts = []
        for side in (0, 1):
            q = rng.uniform(0, LAP, 2600); sh = np.array(L.shore(q))[side]; dd = rng.uniform(-.8, 6.2, len(q)); uu = sh + dd * (1 if side == 0 else -1); zz = L.profile(q, uu)
            x, y, h = L.axis(q); x, y = x + uu * np.cos(h), y + uu * np.sin(h)
            for k in np.flatnonzero((zz > -1.2) & (zz < lap.Z0 + 1.2) & ((q < B0) | (q > B1))):
                parts.append((k % 7, rng.uniform(.45, 1.15), rng.uniform(0, 6.28), (x[k], y[k], zz[k] + .1)))
        stone = {}                                                # fourteen shared stones: dry ones and wet, dark ones from the waterline
        for k, pr in enumerate(protos):
            for wet in (0, 1):
                n = len(pr.verts); o = np.zeros(n); rr = pr.transformed(1., 0., (0, 0, 0)); rr.attrs = dict(rock=o + 1 - .5 * wet, sand=o, grass=o, scree=o, snow=o, moss=o, wet=o + .5 * wet, retaining=o, road_d=o + 20); rr.uv = rr.verts[:, :2]
                ob = rr.build(self.one, "MIA_Riprap%d%d" % (k, wet), T.material("tropical", L.step), smooth_shade=True, sharp_deg=35); stone[k, wet] = ob.data; bpy.data.objects.remove(ob)
        for k, sc, turn, at in parts:
            ob = bpy.data.objects.new("MIA_Stone", stone[k, int(at[2] < .62)]); ob.location = at; ob.scale = (sc,) * 3; ob.rotation_euler.z = turn; self.one.objects.link(ob)

    @staticmethod
    def bare(s, u):
        """0..1: where the lawn has dried out. Shared by the ground colour and the tufts."""
        a = np.asarray(s) / LAP * math.tau; R = LAP / math.tau; x, y = R * np.cos(a), R * np.sin(a)
        return np.clip(E(-.18, .34, .8 * perlin(x / 7.5, (y + 3. * u) / 7.5, 21) + .5 * perlin((x + 2 * u) / 2.3, (y - u) / 2.3, 22)), 0, 1)

    def wear(self):
        street.wear(self)

    def boulevard(self):
        street.boulevard(self)

    def signals(self):
        street.signals(self)

    def signs(self):
        street.signs(self)

    CLOUD0 = float(os.environ.get("MIA_CLOUD", 0.))               # metres: which part of the cloud field lies over frame 0

    def clouds(self):
        street.cloud_shadows(self)

    def at(self, s, u):
        s, u = np.broadcast_arrays(np.asarray(s, float), np.asarray(u, float)); x, y, h = self.land.axis(s); return np.stack([x + u * np.cos(h), y + u * np.sin(h), self.land.profile(s, u)], -1)

    # ---------------------------------------------------------------- plants
    def plants(self):
        rng = np.random.default_rng(77); names, pos, scale = [], [], []

        def put(sp, s, u, k):
            names.append(sp); pos.append(self.at(s, u)); scale.append(k)
        dry = lambda q: not (B0 - 14 < q < B1 + 14); town = lambda q: lap.BLV0 - 12 < q < lap.BLV1 + 28
        q = 4.0
        while q < LAP - 5:                                        # verge palms: uneven groups with gaps where the bay opens
            gap = 9 + 5 * rng.random() + (22 if rng.random() < .16 else 0)
            if dry(q) and not MO - 5 < q < EX + 5 and not town(q):
                put(("palm_royal", "palm_coconut", "palm_date", "palm_fan")[int(rng.choice(4, p=[.34, .40, .16, .10]))], q, 12.4 + rng.uniform(-.5, 1.4), rng.uniform(.42, 1.12))
                if rng.random() < .35:
                    put("palm_coconut", q + 4, 17.3 + rng.uniform(-.3, .4), rng.uniform(.7, 1.0))
            q += gap
        for q in np.arange(lap.BLV0 + 3, lap.BLV1 + 6, 9.6):      # the boulevard's own row, planted together but not grown alike
            put("palm_royal" if rng.random() < .72 else "palm_coconut", q + rng.uniform(-.5, .5), 11.1, rng.uniform(.62, .98))
        for q in np.arange(9, LAP, 13.25):
            if dry(q) and not MO - 4 < q < EX + 4:
                put("palm_fan", q + rng.uniform(-1.2, 1.2), -9.7 + rng.uniform(-.3, .3), rng.uniform(.38, .92))
            if dry(q) and not MO - 5 < q < EX + 5:
                put("palm_royal" if rng.random() < .5 else "palm_coconut", q + 5 + rng.uniform(-2, 2), -31.8 - 2 * rng.random(), rng.uniform(.75, 1.05))
        for _ in range(64):                                       # the planted roof of the tunnel
            put(("palm_royal", "palm_coconut", "palm_fan", "bougainvillea")[rng.integers(0, 4)], rng.uniform(MO + 4, EX - 4), rng.uniform(-46, 27), rng.uniform(.65, 1.1))
        for s0 in (MO, EX):
            for u in np.arange(-33, 16, 1.7):
                put("bougainvillea" if rng.random() < .55 else "scrub_salt", s0 + (2.6 if s0 == MO else -2.6) + rng.uniform(-.5, .5), u + rng.uniform(-.5, .5), rng.uniform(.55, 1.0))
        wind = veg.Wind(speed=4.2, heading=math.radians(160), t0=self.f0() / 30., loop=60.)
        lib = veg.Library(quality=self.q, season="summer", wind=wind, seed=4, collection=self.one, hero_variants=1)
        import vegetation_scatter as vs
        n = len(names); P = vs._finish(rng, np.array(names, dtype=object), np.array(pos), (1., 1.)); P.scale = np.array(scale)
        P.tilt = P.tilt * .6 + np.where(np.isin(P.species, ('palm_coconut', 'palm_fan')), rng.gamma(2., .028, n), rng.gamma(1.5, .012, n)); low = np.isin(P.species, ("bougainvillea", "scrub_salt"))
        lib.place(P.filter(~low), camera_path=self.cam_path, name="Palms"); lib.place(P.filter(low), lod=1, name="Shrubs")
        hang, yaw = [], []                                         # bougainvillea spilling out of the trough over the stone
        for s0, d in ((MO, -1), (EX, 1)):
            x, y, h = self.land.axis(s0)
            for u in (-32.4, -28.6, -22.5, -20.1, -11.4, -8.2, -2.4, 6.9, 11.2, 13.4):
                u += rng.uniform(-.5, .5); hang.append((x + u * math.cos(h) - d * .66 * math.sin(h), y + u * math.sin(h) + d * .66 * math.cos(h), float(lap.zc(s0)) + 6.05 + rng.uniform(.75, 1.25))); yaw.append(h + (0. if d < 0 else math.pi))
        H = vs._finish(rng, np.array(["bougainvillea_wall"] * len(hang), dtype=object), np.array(hang), (.5, .8)); H.yaw = np.array(yaw); H.tilt = H.tilt * 0; lib.place(H, lod=1, name="Hanging")
        near = [];                                                # lawn tufts beside the lanes
        for lo, hi, dens in ((9.7, 13.5, 3.2), (13.5, 14.0, 1.6), (16.5, 18, 1.2), (-11.4, -8.0, 3.0)):
            k = int((hi - lo) * LAP * dens); s = rng.uniform(0, LAP, k); u = rng.uniform(lo, hi, k); m = np.array([dry(a) and not MO - 1 < a < EX + 1 and not (town(a) and b > 0) for a, b in zip(s, u)]) & (rng.random(k) < 1.15 - 1.05 * self.bare(s, u)); near.append(np.c_[s[m], u[m]])
        near = np.concatenate(near); G = vs._finish(rng, np.array(["grass_lawn"] * len(near), dtype=object), self.at(near[:, 0], near[:, 1]), (.7, 1.2)); lib.col = self.near; lib.place(G, camera_path=self.cam_path, name="Lawn"); lib.col = self.one
        # houses' gardens
        F = self.land.fr; nm, ps = [], []
        for a0, a1, b0, b1, h in ISLES[:2]:
            for _ in range(46):
                a = rng.uniform(a0 + 12, a1 - 12); b = b0 + rng.choice([5, 9, 34, 42]) + rng.uniform(-2, 2); nm.append(("palm_royal", "palm_coconut", "palm_coconut", "bougainvillea")[rng.integers(0, 4)]); ps.append([*F.world(a, b), h])
        lib.place(vs._finish(rng, np.array(nm, dtype=object), np.array(ps), (.65, 1.05)), camera_path=self.cam_path, name="Gardens"); self.veg = lib

    # ---------------------------------------------------------------- lamps, wing walls
    def furniture(self):
        two, one = geo.lamp_post(self.mats), geo.lamp_post(self.mats, 11., (1,)); n = 24
        for i in range(n):
            s = (i + .35) * LAP / n
            if MO - 6 < s < EX + 6:
                continue
            br = B0 - 5 < s < B1 + 5
            for me, u, turn in (((one, -7.3, 0.), (one, -12.05, math.pi)) if br else ((two, -9.7, 0.),)):
                x, y, h = self.land.axis(s); o = bpy.data.objects.new("MIA_Post_%02d" % i, me)
                o.location = (x + u * math.cos(h), y + u * math.sin(h), float(lap.zc(s)) + (-.1 if br else 0.)); o.rotation_euler.z = h + turn; self.one.objects.link(o)
        for s0, d in ((MO, -1), (EX, 1)):
            x, y, h = self.land.axis(s0); o = bpy.data.objects.new("MIA_PortalFacing", geo.portal_facing(self.mats, d, 6.05, int(s0))); o.location = (x, y, float(lap.zc(s0)) + .05); o.rotation_euler.z = h; self.one.objects.link(o)
        for s0, d in ((MO, -1), (EX, 1)):                          # stone wings close the cut beside the portals
            for a, b in ((13.4, 24.), (-43., -32.8)):
                g = geo.Geo(); n = 12; us = np.linspace(a, b, n); hi = lap.Z0 + 7.75 - np.maximum(np.maximum(us - 15.5, -34.9 - us), 0) * .5
                P = []
                for dy, k in ((.55, 0), (.55, 1), (0., 1), (0., 0)):
                    P.append(np.c_[us, np.full(n, d * dy), np.where(k, hi, 0.)])
                g.grid(P, "coral", False, flip=d > 0); g.grid([np.c_[us, np.full(n, d * .65), hi], np.c_[us, np.full(n, d * .65), hi + .25], np.c_[us, np.full(n, -d * .15), hi + .25]], "concrete", flip=d > 0)
                x, y, h = self.land.axis(s0); o = bpy.data.objects.new("MIA_Wing", g.mesh("MIA_Wing", self.mats)); o.location = (x, y, 0); o.rotation_euler.z = h; self.one.objects.link(o)

    # ---------------------------------------------------------------- the waterfront path beside the lanes, and the people on it
    PATH = 15.25                                                  # middle of the 2.3 m wide concrete path

    def path(self):
        import people
        rng = np.random.default_rng(31); runs = ((B1 + 16, LAP), (0., MO - 26))
        for a, b in runs:
            n = max(2, int(round((b - a) / 1.55))); e = np.linspace(a, b, n + 1); g = geo.Geo()          # cast in bays with open joints, each settled a little differently
            for s0, s1 in zip(e, e[1:]):
                q = np.array([s0 + .008, s1 - .008]); us = np.array([-1.15, -1.13, 1.13, 1.15]) + self.PATH; dz = rng.normal(0, .004); x, y, h = self.land.axis(q); z = self.land.profile(q, self.PATH) + .06 + dz
                top = np.stack([np.c_[x + u * np.cos(h), y + u * np.sin(h), z - k] for u, k in zip((us[0], us[0], *us[1:3], us[3], us[3]), (.25, .012, 0, 0, .012, .25))], 1); g.grid(top, "path")
            o = bpy.data.objects.new("MIA_Path", g.mesh("MIA_Path", self.mats)); self.one.objects.link(o)
        bench, bin_, light = geo.bench(self.mats), geo.litter_bin(self.mats), geo.path_light(self.mats)

        def stand(me, s, u, turn=0.):
            p = self.at(s, u); o = bpy.data.objects.new(me.name, me); o.location = p; o.rotation_euler.z = float(self.land.axis(s)[2]) + turn; self.one.objects.link(o)
        for a, b in runs:
            for i, s in enumerate(np.arange(a + 9, b - 6, 17.)):
                stand(light, s, self.PATH - 1.5)
                if i % 3 == 1:
                    stand(bench, s + 5, self.PATH + 1.75, math.pi / 2); stand(bin_, s + 7.2, self.PATH + 1.7)
        f0 = self.f0(); A = street.crowd(self)
        near = lambda t: (float(np.interp(t * 30 - f0, self.ego["frame"], self.ego["x"])), float(np.interp(t * 30 - f0, self.ego["frame"], self.ego["y"])), 5.)
        self.crowd = people.add_actors(A, self.near, camera=near, lod=1)

    # ---------------------------------------------------------------- the port to the south
    def put(self, me, a, b, z, turn=0., name=None, col=None):
        x, y = self.land.fr.world(a, b); o = bpy.data.objects.new(name or me.name, me); o.location = (x, y, z); o.rotation_euler.z = math.atan2(self.land.step[1], self.land.step[0]) - math.pi / 2 + turn
        (col or self.one).objects.link(o); return o

    def port(self):
        solid_isle("MIA_Quay", ISLES[2], self.land, self.mats, self.one, "asphalt"); quay = ISLES[2][3]
        self.put(geo.ship(self.mats), 610, quay + 17.5, 0, name="MIA_Ship")
        self.put(street.cruise(self.mats), 205, quay + 18.5, 0, name="MIA_Cruise")
        for i, (a, b) in enumerate(((420, -330), (505, -332), (610, -336), (715, -334))):
            self.put(geo.stacks(self.mats, 66, 80, 5 + i), a, b - 60, 2.7)
        kit = B.Kit("miaport", seed=8, route=self.cam_path.tolist()); ang = math.atan2(self.land.step[1], self.land.step[0])
        for a, h in ((545, 64), (640, 64), (690, 64), (735, 64)):
            x, y = self.land.fr.world(a, quay - 14); kit.part("dock_crane", at=(x, y, 2.7), yaw=ang + math.pi, height=h)
        for a in (60, 130, 250, 320, 790):
            x, y = self.land.fr.world(a, quay - 40); kit.add("shed", at=(x, y, 2.7), yaw=ang + math.pi)
        kit.build(self.one); self.kits.append(kit)

    def homes(self):
        rng = np.random.default_rng(6); ang = math.atan2(self.land.step[1], self.land.step[0]); kit = B.Kit("miahome", seed=21, route=self.cam_path.tolist())
        for i, sp in enumerate(ISLES[:2]):
            solid_isle("MIA_Isle%d" % i, sp, self.land, self.mats, self.one, "soil")
            for a in np.arange(sp[0] + 26, sp[1] - 18, 31.):
                x, y = self.land.fr.world(a + rng.uniform(-3, 3), sp[2] + 17); kit.add("canal_house", at=(x, y, sp[4]), yaw=ang, width=float(rng.uniform(16, 22)), floors=int(rng.integers(2, 4)))
                g = geo.Geo(); g.box(-1.1, 1.1, 0, 13, .75, .95, "teak")
                for yy in (.6, 6, 12.4):
                    for xx in (-1.15, 1.15):
                        g.tube([[xx, yy, -3], [xx, yy, 1.6]], .14, "concrete_dark", 7)
                self.put(g.mesh("MIA_Dock", self.mats), a, sp[2] + .5, 0, math.pi / 2 * 1 + 0)
        kit.build(self.one); self.kits.append(kit)
        sails = [geo.sailboat(self.mats, L, False, k) for k, L in enumerate((10.5, 12.5, 9.2))]; swing = math.radians(35)
        for i in range(17):                                       # boats at anchor lie to the breeze together
            a, b = rng.uniform(0, 830), (rng.uniform(70, 160) if i < 11 else rng.uniform(-228, -138))
            if b > 0 and 300 < a < 330:
                continue
            self.put(sails[i % 3], a, b, 0, swing + rng.normal(0, .12), "MIA_Anchored_%d" % i)

    # ---------------------------------------------------------------- the city: far away, so it travels with the car once per loop
    def skyline(self):
        col = bpy.data.collections.new("MIA_City"); self.root.children.link(col); rng = np.random.default_rng(19); kit = B.Kit("miacity", seed=44)
        P0 = np.array(self.land.axis(330.)[:2]); f, r = self.land.dir, np.array([self.land.dir[1], -self.land.dir[0]]); used, shapes = [], {}
        tint = [(.88, .87, .83), (.86, .80, .70), (.90, .84, .75), (.78, .84, .86), (.88, .74, .64)]

        def tower(ahead, right, style, h, far=False, **k):
            p = P0 + f * ahead + r * right
            if any(np.hypot(*(p - q)) < 52 for q in used):
                return
            used.append(p)
            if far:                                               # beach-front apartment towers of our own, a dozen shapes shared by all
                n = max(8, int(h / 3.3)); have = shapes.setdefault(min((12, 18, 26, 34, 42), key=lambda q: abs(q - n)), []); size = [k for k, v in shapes.items() if v is have][0]
                if len(have) < 3:
                    have.append(geo.tower(self.mats, len(have) + size, size))
                o = bpy.data.objects.new("MIA_Tower", have[int(rng.integers(0, len(have)))]); o.location = (*p, 1.8); o.scale.z = float(np.clip(n / size, .85, 1.18)); o.rotation_euler.z = B.face(*p, *P0) + rng.uniform(-.75, .75); col.objects.link(o); return
            kit.add(style, at=(*p, 1.8), yaw=B.face(*p, *P0) + rng.uniform(-.7, .7), lod=3 if far or ahead > 1720 else 2, **{a: b for a, b in k.items()}, **({"floors": int(h / 3.2)} if style in ("condo", "deco_hotel") else {"height": h}))
        for _ in range(130):                                      # the beach front: tallest at the south point, falling away to the north
            x = rng.normal(120, 480) if rng.random() < .62 else rng.uniform(-1900, 1050); d = 1640 + rng.uniform(0, 900) + abs(x) * .1
            h = (42 + 105 * math.exp(-((x - 260) / 280) ** 2) + 55 * math.exp(-((x + 520) / 300) ** 2)) * rng.uniform(.45, 1.15)
            pale = rng.random() < .78                             # rendered walls with separate windows; the rest are balcony slabs and glass
            tower(d, x, "deco_hotel" if pale else "condo" if rng.random() < .6 else "glass_tower", h, tint=tint[rng.integers(0, 5)], **(dict(width=float(rng.uniform(22, 38)), depth=float(rng.uniform(20, 30)), far=True) if pale else {}))
        for x, h in ((205, 138), (300, 152), (372, 118), (120, 98), (-40, 88), (-150, 104)):
            tower(1540 + rng.uniform(-50, 50), x, "deco_hotel" if h not in (152, 104) else "glass_tower", h, far=h not in (152, 104), tint=tint[rng.integers(0, 3)], width=34., depth=26.)
        for _ in range(46):
            tower(rng.uniform(1420, 1700), rng.uniform(-1300, 800), "condo", rng.uniform(14, 34), width=float(rng.uniform(30, 60)), tint=tint[rng.integers(0, 5)])
        made = kit.build(col); self.kits.append(kit); g = geo.Geo()
        c = lambda a, x, z: [*(P0 + f * a + r * x), z]
        g.grid([[c(a, x, z) for x in np.linspace(-4200, 3200, 60)] for a, z in ((1340, -1), (1346, 1.6), (1380, 1.8), (5000, 2.))], "soil", flip=True)
        o = bpy.data.objects.new("MIA_BeachLand", g.mesh("MIA_BeachLand", self.mats)); col.objects.link(o)
        import vegetation_scatter as vs
        n = 900; a = 1352 + rng.gamma(1.4, 40, n); x = rng.uniform(-1900, 1300, n); ps = np.array([c(i, j, 1.7) for i, j in zip(a, x)])
        lib = self.veg; keep = lib.col; lib.col = col
        obs = lib.place(vs._finish(rng, np.array(["palm_royal", "palm_coconut", "plane", "stone_pine"], dtype=object)[rng.choice(4, n, p=[.25, .25, .3, .2])], ps, (.7, 1.25)), lod=3, cull=False, name="Shore"); lib.col = keep
        self.city = bpy.data.objects.new("MIA_CityRoot", None); self.root.objects.link(self.city)
        for o in [q for q in col.objects if q.parent is None and not (q.hide_render and q.name.startswith("VEG_") and q not in obs)]:
            o.parent = self.city
        t = (FR + self.f0()) / 1800.; key(self.city, np.c_[self.land.step[0] * t, self.land.step[1] * t, 0 * t], "location"); self.moving.append(self.city)

    def f0(self):
        """Loop frame that this clip's frame 0 stands for."""
        return {"loop": 0, "departure": 0, "arrival": 360}[self.clip]

    # ---------------------------------------------------------------- water and boats
    def sea(self):
        # the speedboat's run: under the bridge from the north, a wide turn, then alongside the causeway ahead of the car
        F = self.land.fr; c = np.array([(380, 330), (460, 190), (540, 62), (595, -18), (655, -72), (725, -90), (820, -92), (940, -98), (1080, -98), (1220, -108), (1420, -150)], float)
        q = np.linspace(0, len(c) - 1, 600); i = np.clip(q.astype(int), 0, len(c) - 2); u = (q - i)[:, None]; g = lambda j: c[np.clip(j, 0, len(c) - 1)]
        cr = g(i) + .5 * u * (g(i + 1) - g(i - 1) + u * (2 * g(i - 1) - 5 * g(i) + 4 * g(i + 1) - g(i + 2) + u * (3 * (g(i) - g(i + 1)) + g(i + 2) - g(i - 1))))
        x, y = F.world(cr[:, 0], cr[:, 1]); path = np.c_[x, y]; st = np.r_[0, np.cumsum(np.hypot(*np.diff(path, axis=0).T))]; sa = np.interp(850, cr[:, 0], st)
        self.run = dict(path=path, st=st, v=17.5, t0=float(np.argmax(self.ego["s"] > 560)) / 30. - sa / 17.5)      # 310 m ahead when the car tops the bridge
        main = path[(cr[:, 0] > 560) & (cr[:, 0] < 1220)][::6]; foc = np.r_[self.land._focus(), main[::-1] - self.land.step, main]
        self.bay = Bay(land=self.land, focus=foc, wind=4.6, wind_deg=160, quality=self.q, kind="tropical", tint=(.006, .078, .092), band=7000, laps=(-3, 6), seed=5); b = self.bay; R = self.run
        R["near"], R["s"], R["c"] = [], [], []
        for k in (0, 1):
            X, Y = b.x + k * self.land.step[0], b.y + k * self.land.step[1]; d, _, side, i, u = polyline_query(X, Y, path[::4]); m = d < 95; e = st[::4]
            R["near"].append(m); R["s"].append((e[i] * (1 - u) + e[np.minimum(i + 1, len(e) - 1)] * u)[m]); R["c"].append((d * side)[m])
        b.boat = R; self.water = b.build(self.root, "MIA_Bay", self.f0() / 30.)

    def boats(self):
        R = self.run; me = geo.speedboat(self.mats); t = (FR + self.f0()) / 30.; bump = lambda k, p: np.sin(math.tau * k * t / 60 + p)
        for n, (shift, k) in enumerate(((0., 0), (60., 1))):       # the same boat before and after the loop point
            d = R["v"] * (t + shift - R["t0"]); q = np.clip(d, 0, R["st"][-1]); at = lambda a, i: np.interp(a, R["st"], R["path"][:, i])
            x, y = (at(q, i) - k * self.land.step[i] for i in (0, 1)); hx, hy = (at(np.minimum(q + 3, R["st"][-1]), i) - at(np.maximum(q - 3, 0), i) for i in (0, 1)); hd = np.unwrap(np.arctan2(-hx, hy))
            lean = -np.gradient(hd, t) * R["v"] / 9.81 * .7
            o = bpy.data.objects.new("MIA_Speedboat_%d" % n, me); self.root.objects.link(o)
            key(o, np.c_[x, y, .22 + .06 * bump(71, 0) + .035 * bump(113, 1)], "location"); key(o, np.c_[math.radians(4.2) + .022 * bump(71, 1.2) + .012 * bump(113, 2), lean + .02 * bump(37, 0), hd], "rotation_euler")
            keyhide(o, (d < 2) | (d > R["st"][-1] - 2)); self.moving.append(o)
        sail = geo.sailboat(self.mats, 11.5, True, 4); F = self.land.fr; ang = math.atan2(self.land.step[1], self.land.step[0]) - math.pi / 2
        for i, (a, b, hd, v) in enumerate(((395, -175, -.5, 2.), (760, 125, .9, 1.7), (560, -190, -.35, 2.1), (150, -165, 2.6, 1.8))):
            for k in (-1, 0, 1, 2):                               # nearly hove-to: a slow closed drift, so that every lap shows the same boat
                o = bpy.data.objects.new("MIA_Sailing_%d_%d" % (i, k), sail); self.root.objects.link(o); w = 5.5 * v * np.sin(math.tau * (t / 60 - a / LAP * .85))
                x, y = F.world(a + k * self.land.lap, b); key(o, np.c_[x - math.sin(ang + hd) * w, y + math.cos(ang + hd) * w, .05 * np.sin(math.tau * 13 * t / 60 + i)], "location")
                key(o, np.c_[0 * t, .13 + .03 * np.sin(math.tau * 11 * t / 60 + i), 0 * t + ang + hd], "rotation_euler"); self.moving.append(o)

    # ---------------------------------------------------------------- traffic
    def traffic(self):
        lib = traffic.Library(collection=self.root, region="miami" if "miami" in traffic.flow.MIXES else "newyork", quality=self.q); t = (FR + self.f0()) / 30.
        N = 1800; s0 = self.ego["s"]; at = lambda f: np.interp(np.mod(f, N), np.arange(N + 1), np.r_[s0, s0[0] + LAP]) + np.floor(np.asarray(f, float) / N) * LAP
        f = t * 30; me = at(f); here = np.interp(FR, self.ego["frame"], self.ego["here"]); road1, road2 = self.surf; ramp = lambda a, b, x: E(a, b, x)

        self.tracks = []

        def drive(kind, seed, S, u, surf, hidden=None, **k):
            q = S % LAP; kk = np.floor(S / LAP); p = surf.point(q, u); fr = surf.frame(q); p = np.array(p) + kk[:, None] * surf.c.step[None]
            gap = float(np.min(np.hypot(*(p[:, :2] - np.c_[np.interp(FR, self.ego["frame"], self.ego["x"]), np.interp(FR, self.ego["frame"], self.ego["y"])]).T)))
            v = lib.spawn(kind, seed=seed, lod=traffic.lod_for(gap), **k); du = np.gradient(u * np.ones(len(S)), S) if np.ndim(u) else 0
            key(v.root, p, "location"); key(v.root, np.c_[np.arctan(fr["grade"]), 0 * q, np.unwrap(fr["yaw"]) - du], "rotation_euler")
            for i, w in enumerate(v.wheels):
                key(w, -S / v.R, "rotation_euler") if False else key(w, np.c_[-S / v.R, 0 * S, 0 * S], "rotation_euler")
            if hidden is not None:
                keyhide(v.root, hidden)
            self.moving.append(v.root); self.tracks.append((kind, S, u + 0 * S, v.root)); return v
        dev = s0 - LAP * np.arange(N) / N; w = np.fft.rfftfreq(N); calm = np.fft.irfft(np.fft.rfft(dev) * np.exp(-2 * (math.pi * w * 180) ** 2), N); free = lambda q: np.interp(np.mod(np.asarray(q) * 30, N), np.arange(N + 1), np.r_[calm, calm[0]]) + LAP * np.asarray(q) / 60
        slow = lambda S: np.clip(-np.gradient(np.gradient(S, t), t) * 1.4 - .15, 0, 1) + (np.gradient(S, t) < .3)
        q = t if self.clip == "departure" else t - 12             # clip seconds; near the dark join nobody else is in the narrow tunnel
        away = {"loop": 0 * t, "departure": 105 * E(.4, 8.5, q), "arrival": 105 * (1 - E(1.2, 10.6, q))}[self.clip]
        edge = (lambda S: S > MO + 118) if self.clip == "departure" else (lambda S: S < EX - 118) if self.clip == "arrival" else (lambda S: np.zeros(len(S), bool))
        squeeze = (lambda S, u: u + (lap.W - u) * E(MO + 42, MO + 92, S)) if self.clip == "departure" else (lambda S, u: u + (lap.W - u) * E(EX - 42, EX - 92, S)) if self.clip == "arrival" else (lambda S, u: u)
        for kd, seed, gap, u in (("sedan", 5, 150, -lap.W), ("suv", 8, 96, -lap.W), ("sedan", 31, 212, 0.), ("van", 12, 255, lap.W)):
            S = lap.drive(lambda q: free(q) + gap, t + 60, lap.STOP - .4) - LAP + away; v = drive(kd, seed, S, squeeze(S, u + 0 * S), road1, hidden=edge(S) if self.clip != 'loop' else None); self.moving_brakes.append((v.set_lamps, slow(S)))
        # an open two-seater keeps us company: ahead in the left lane, beside us at the light, first away, then left again
        import supercars
        kt = np.array([0, 10, 20, 28, 33, 36.8, 44, 52, 60.]); kg = np.array([17, 26, 21, 6.5, 1.2, 1.2, 21, 27, 17.]); T3, G3 = np.r_[kt[:-1] - 60, kt, kt[1:] + 60], np.r_[kg[:-1], kg, kg[1:]]; tm = np.mod(t, 60)
        j = np.clip(np.searchsorted(T3, tm, 'right') - 1, 0, len(T3) - 2); q = (tm - T3[j]) / (T3[j + 1] - T3[j]); gap = G3[j] + (G3[j + 1] - G3[j]) * q * q * q * (q * (6 * q - 15) + 10)
        S = at(f + 12) + gap + away; u = squeeze(S, -lap.W * (1 - E(16.5, 21, tm) + E(39.5, 43.5, tm))); root, pose = supercars.build("roadster", colour="sky", finish="dusty", lamps="day", lod=0, seed=3, collection=self.root)
        q, kk = S % LAP, np.floor(S / LAP); p = np.array(road1.point(q, u)) + kk[:, None] * road1.c.step[None]; fr = road1.frame(q); turn = np.gradient(u, t) / np.maximum(np.gradient(S, t), 4.)
        key(root, p, "location"); key(root, np.c_[np.arctan(fr["grade"]), 0 * q, np.unwrap(fr["yaw"]) - turn], "rotation_euler"); self.moving.append(root); self.tracks.append(("roadster", S, u, root)); keyhide(root, edge(S)) if self.clip != 'loop' else None; d0 = np.floor(S[0] / LAP) * LAP
        self.roadster = (pose, S - d0, slow(S), (tm > 15.) & (tm < 20.5), (tm > 38) & (tm < 43)); self.tm = tm
        # a delivery truck stands beyond the crossing, pulls out before our light changes and climbs the bridge: the reason for the lane change
        tv = np.mod(t - 13.5, 60) + 13.5; go = np.maximum(tv - 32., 0); acc = np.minimum(go, 9.) ; S = 499 + .60 * acc ** 2 + 10.8 * np.maximum(go - 9, 0) + np.floor((t - 13.5) / 60) * LAP
        v = drive("box_truck", 4, S, 7.05 - 3.4 * E(32.5, 37.5, tv), road1, hidden=(tv > 58.5) | (tv < 13.7)); self.truck = v; self.truck_on = tv < 38
        # a city bus calls at the stop in its red lane
        tv = np.mod(t - 13.5, 60) + 13.5; V = 11.; S = 418 - np.where(tv < 26, .5 * V / 7.5 * np.maximum(26 - tv, 0) ** 2 * (26 - tv < 7.5) + (V * 7.5 / 2 + V * (26 - tv - 7.5)) * (26 - tv >= 7.5), 0) + np.floor((t - 13.5) / 60) * LAP
        v = drive("city_bus", 12, S, 7.05, road1, hidden=(tv > 45) | (tv < 13.7)); self.moving_brakes.append((v.set_lamps, ((tv > 19) & (tv < 45)).astype(float)))
        kinds = ("suv", "sedan", "compact", "taxi_yellow", "suv", "van", "exotic_mid", "sedan", "delivery_van", "estate", "suv"); rng = np.random.default_rng(15)
        self.oncoming = []
        for i, kd in enumerate(kinds):                             # the other carriageway, one lap towards us per minute, halted by the same red light
            lane = (-lap.W, 0., lap.W)[(i * 2 + 1) % 3]; s1 = LAP * (i + .4 * rng.random()) / len(kinds)
            S = lap.drive(lambda q: s1 + LAP * np.asarray(q) / 60 + 5 * np.sin(math.tau * np.asarray(q) / 60 + i), t + 60, LAP - lap.LINE - 7 - (8.6 if kd == "city_bus" else 4.8)) - LAP; rel = np.mod((LAP - S) - here + 40, LAP) - 40; world = here + rel; k = np.floor(world / LAP); self.oncoming.append((lane, world)); S2 = LAP - (world - k * LAP); j = np.abs(np.diff(rel, prepend=rel[0])) > 100
            q = np.mod(S2, LAP); p = np.array(road2.point(q, lane + 0 * q)); fr = road2.frame(q); p[:, :2] += k[:, None] * self.land.step
            v = lib.spawn(kd, seed=40 + i, lod=1); key(v.root, p, "location"); key(v.root, np.c_[np.arctan(fr["grade"]), 0 * q, np.unwrap(fr["yaw"])], "rotation_euler")
            for w in v.wheels:
                key(w, np.c_[-S / v.R, 0 * S, 0 * S], "rotation_euler")
            keyhide(v.root, j | np.roll(j, -1) | np.roll(j, 1)); self.moving.append(v.root)
        self.cars = lib

    def frame(self, f):
        i = int(f) + 1                                            # FR starts one frame early
        for lamp, a in self.moving_brakes:
            lamp(brake=float(min(a[i], 1.)))
        if hasattr(self, "roadster"):
            import supercars
            pose, d, br, l, r = self.roadster; tb = float(self.tm[i]); pose(distance=float(d[i]), brake=float(min(br[i], 1)), turn_l=supercars.blink(tb) * float(r[i]), turn_r=supercars.blink(tb) * float(l[i])); b = supercars.blink(tb) * float(self.truck_on[i]); self.truck.set_lamps(turn_l=b, turn_r=b)
        if hasattr(self, "crowd"):
            self.crowd.pose(int(f + self.f0()) + 1)
        if hasattr(self, "shops"):
            self.shops.pose(int(f + self.f0()) + 1)
        if hasattr(self, "water"):
            self.bay.update(self.water, (f + self.f0()) / 30.)
