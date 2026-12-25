"""What moves besides the car: one oncoming vehicle that laps the other way, and a flock gliding between the peaks."""
import math, sys
import bpy
import numpy as np


class Oncoming:
    """Drives the lap backwards in exactly 60 s, so it closes with the loop and meets the car twice."""

    def __init__(self, col, S, kind="estate", start=0., seed=5):
        import traffic
        self.S = S; self.start = start; self.v = traffic.Library(collection=col, quality="final").spawn(kind, name="ELY_T0", seed=seed, lod=1)      # it passes at a closing speed of 80 km/h: the nearest level only costs memory; self.v.set_lamps(drl=1)
        s = np.arange(0, S.length + 1, 1.); self.s = s; self.p = np.array([S.point(a, S.lane_center("L1", a)) for a in s]); fr = [S.frame(a) for a in s]
        self.yaw = np.unwrap([float(f["yaw"]) for f in fr]); self.grade = np.array([float(f["grade"]) for f in fr]); self.bank = np.array([float(f["bank"]) for f in fr]); self.kap = np.array([float(f["kappa"]) for f in fr])
        self.root = self.v.root; self.root.name = "ELY_Oncoming"; self.wheels = [(w, w.rotation_euler.copy()) for w in self.v.wheels]

    def at(self, f):
        L = self.S.length; d = f / 1800. * L; s = (self.start - d) % L; g = lambda a: float(np.interp(s, self.s, a))
        y0 = g(self.yaw) + math.pi
        for fr in (f - 1, f, f + 1):                    # neighbours keyed too: true blur whatever order the frames come in
            d_ = fr / 1800. * L; s_ = (self.start - d_) % L; q = [float(np.interp(s_, self.s, self.p[:, i])) for i in range(3)]; y = float(np.interp(s_, self.s, self.yaw)) + math.pi; y = y0 + (y - y0 + math.pi) % math.tau - math.pi
            self.v.drive(fr + 1, tuple(q), y, d_, steer=0., pitch=-math.atan(float(np.interp(s_, self.s, self.grade))), roll=0.)


class Flock:
    t0 = 0                                              # loop frame of clip frame 0

    def __init__(self, col, centre, radii, z, n=9, seed=4, span=2.1, phase=0., turn=0.):
        g = np.random.default_rng(seed); m = bpy.data.materials.new("ELY_Bird"); m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]; b.inputs["Base Color"].default_value = (.035, .032, .03, 1); b.inputs["Roughness"].default_value = .7
        h = span / 2; body = bpy.data.meshes.new("ELY_BirdBody"); k = 8; rings = [(-.42, .012), (-.30, .05), (-.05, .085), (.16, .07), (.27, .045), (.36, .012)]; V = [(r * math.cos(a) * h, y * h, r * .8 * math.sin(a) * h) for y, r in rings for a in np.arange(k) * math.tau / k]
        F = [(i * k + j, i * k + (j + 1) % k, i * k + k + (j + 1) % k, i * k + k + j) for i in range(len(rings) - 1) for j in range(k)]; V += [(-.13 * h, -.62 * h, 0), (.13 * h, -.62 * h, 0), (0, -.34 * h, .01 * h)]; F += [(len(V) - 1, len(V) - 3, len(V) - 2)]; body.from_pydata(V, [], F)
        def wing(sg):
            me = bpy.data.meshes.new("ELY_BirdWing"); t = np.linspace(0, 1, 9); lead = .13 - .02 * t + .10 * np.sin(t * np.pi) - .20 * t ** 3; ch = .27 * (1 - .15 * t) * np.clip(1.25 - t ** 5 * 1.05, 0, 1); zz = .05 * np.sin(t * 2.2)
            v = [(sg * x * h, l * h, z_ * h) for x, l, z_ in zip(t, lead, zz)] + [(sg * x * h, (l - c) * h, z_ * h) for x, l, c, z_ in zip(t, lead, ch, zz)]; me.from_pydata(v, [], [(i, i + 1, i + 10, i + 9) for i in range(8)]); return me
        W = (wing(-1), wing(1)); [q.materials.append(m) for q in (body, *W)]; self.birds = []
        for i in range(n):
            r = bpy.data.objects.new(f"ELY_Bird_{i}", None); col.objects.link(r); parts = []
            for q, me in enumerate((body, *W)):
                o = bpy.data.objects.new(f"ELY_Bird_{i}_{q}", me); o.parent = r; col.objects.link(o); parts.append(o)
            row = (i + 1) // 2; self.birds.append((r, parts, -row * 3.6 + g.normal(0, 1.2), (1 if i % 2 else -1) * row * 2.7 + g.normal(0, .8), g.normal(0, 1.1), g.uniform(0, 1), g.integers(7, 11)))
        self.c, self.R, self.z, self.phase, self.turn = centre, radii, z, phase, turn; self.len = math.pi * (3 * sum(radii) - math.sqrt((3 * radii[0] + radii[1]) * (radii[0] + 3 * radii[1])))

    def _pos(self, a):
        x, y = self.R[0] * math.cos(a), self.R[1] * math.sin(a); c, s = math.cos(self.turn), math.sin(self.turn); return np.array([self.c[0] + x * c - y * s, self.c[1] + x * s + y * c, self.z + 9 * math.sin(2 * a + 1)])

    def at(self, f):
        for r, parts, back, side, up, ph, nf in self.birds:
            for q in (f - 1, f, f + 1):
                a = math.tau * ((q + self.t0) / 1800. + self.phase + back / self.len); p, p1 = self._pos(a), self._pos(a + .004); d = p1 - p; y = math.atan2(-d[0], d[1]); t = (q + self.t0) / 1800.
                w = math.sin(math.tau * (t * 3 + ph)); r.location = p + [math.cos(y) * (side + w * .7), math.sin(y) * (side + w * .7), up + .8 * math.sin(math.tau * (2 * t + ph))]
                r.rotation_euler = (math.asin(max(-1, min(1, d[2] / np.linalg.norm(d)))), -.35 + .08 * w, y); k = q + 1; r.keyframe_insert("location", frame=k); r.keyframe_insert("rotation_euler", frame=k)
                burst = max(0., math.sin(math.tau * (t * nf + ph)) - .45) / .55; fl = .10 + burst * .62 * math.sin(math.tau * (t * 170 + ph))     # mostly gliding, short bursts of wing beats
                parts[1].rotation_euler.y, parts[2].rotation_euler.y = fl, -fl; [o.keyframe_insert("rotation_euler", index=1, frame=k) for o in parts[1:]]


def clear_keys(obs):
    for o in obs:
        if o.animation_data:
            o.animation_data_clear()
