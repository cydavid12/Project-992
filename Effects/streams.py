"""Small rivulets that run down the bodywork, slow where the surface turns, and split when they meet a panel gap."""
import numpy as np
import bpy
from mathutils import Vector
from nodes import object_for, set_mesh
from surface import anchor_transform, rain_direction
import beads

STEP = .004          # m between path points
GAP = .0025          # a jump larger than this is a panel break


def _trace(S, start, normal, pull, rng, length, depth=0):
    """Follow the surface downhill. Returns list of (points, normals, dwell, delay) branches."""
    P, N, W = [np.array(start)], [np.array(normal)], [1.0]
    wander = 0.0; travelled = 0.0; out = []
    while travelled < length:
        n = N[-1]; g = pull - n * (n @ pull)
        m = np.linalg.norm(g)
        if m < .12:
            break                                        # flat: surface tension holds the water
        wander = .86 * wander + rng.normal(0, .16)
        side = np.cross(n, g / m)
        q = P[-1] + (g / m + side * wander) / np.hypot(1, wander) * STEP
        loc, nn, idx, dist = S.bvh.find_nearest(Vector(q), .02)
        if loc is None:
            break
        loc, nn = np.array(loc), np.array(nn)
        if nn @ n < 0:
            nn = -nn
        turn = float(np.clip(nn @ n, -1, 1))
        if not S.wet[idx] or dist > GAP or turn < .72:
            if depth == 0 and len(P) > 6:                # panel break: water spreads along the gap both ways
                along = np.cross(n, g / m)
                for sgn in (-1, 1):
                    if rng.random() < .75:
                        b = _trace(S, P[-1], n, .35 * pull + sgn * along * (.8 + .3 * rng.random()), rng, .05 + .08 * rng.random(), 1)
                        out += [(p, nr, w, sum(W)) for p, nr, w, _ in b]
            break
        P.append(loc); N.append(nn); W.append(1.0 + 26.0 * (1 - turn)); travelled += STEP
    return ([(np.array(P), np.array(N), np.array(W), 0.0)] if len(P) > 6 else []) + out


class Streams:
    """Paths are traced once per shot; update(frame) moves the running heads."""

    def __init__(self, state, surface, anchor=None, count=140, region=None, design_speed=0.0):
        self.rng = np.random.default_rng([state.seed, 47]); r = self.rng
        self.anchor, self.paths = anchor, []
        w = np.ones(len(surface.t))
        if region is not None:
            c = surface.v[surface.t].mean(1)
            w = np.all((c > region[0]) & (c < region[1]), 1).astype(float)
        steep = 1 - surface.n[:, 2] ** 2
        p, n, _ = surface.sample(count * 3, r, w * np.clip(steep, 0, 1) * (surface.n[:, 2] > -.1))
        if len(p):
            ok, n = surface.open_side(p, n)
            p, n = p[ok], n[ok]
            ok = surface.exposure(p, n, rain_direction(state, design_speed * .5)) > .5
            p, n = p[ok][:count], n[ok][:count]
        pull = np.array([0, -min(design_speed / 18, 1.6), -1.0])
        for i in range(len(p)):
            phase, period = r.random(), r.uniform(3.5, 9.0)      # s between runs down the same path
            width, v = r.uniform(.0011, .0026), r.uniform(.10, .35)  # m, m/s
            for P, N, W, delay in _trace(surface, p[i], n[i], pull, r, r.uniform(.08, .5)):
                self.paths.append((P, N, np.cumsum(W) * STEP, phase, period, width if delay == 0 else width * .7, v, delay * STEP))
        self.R, self.t = anchor_transform(anchor)

    def update(self, state, frame):
        o = object_for("P992_FX_streams", "streams", self.anchor)
        o["p992_streams"] = 0
        flow = state.wetness * min(1.0, .25 + state.precip / 12.0)
        if flow < .1 or not state.on("streams"):
            o.data.clear_geometry(); return o
        t = (frame - state.track_start) / state.fps
        T = state.loop_frames / state.fps
        V, F, base, live = [], [], 0, 0
        for i, (P, N, arc, phase, period, width, v, delay) in enumerate(self.paths):
            if (i * .618034) % 1 > flow:
                continue
            if T:
                period = T / max(1, round(T / period))
            head = ((t / period + phase) % 1) * period * v - delay
            lo, hi = head - .055, min(head, arc[-1])
            sel = np.nonzero((arc >= lo) & (arc <= hi))[0]
            if len(sel) < 5:
                continue
            f = (arc[sel] - lo) / .055                          # 0 tail, 1 head
            rad = width * .5 * (.30 + .5 * f + .75 * np.exp(-((f - .93) / .07) ** 2))
            rad[0] *= .15; rad[-1] *= .3
            v_, f_ = _bead_ribbon(P[sel], N[sel], rad)
            V.append(v_); F.append(f_ + base); base += len(v_); live += 1
        if V:
            set_mesh(o.data, np.concatenate(V) @ self.R.T + self.t, np.concatenate(F))
            if not o.data.materials:
                o.data.materials.append(bpy.data.materials.get("P992_FX_Water") or beads.water_material())
        else:
            o.data.clear_geometry()
        o.visible_shadow = False; o.visible_diffuse = False
        o["p992_streams"] = live
        return o


def _bead_ribbon(P, N, rad, seg=6):
    """Closed half-round water thread lying on the surface."""
    T = np.gradient(P, axis=0); T /= np.maximum(np.linalg.norm(T, axis=1), 1e-9)[:, None]
    B = np.cross(N, T); B /= np.maximum(np.linalg.norm(B, axis=1), 1e-9)[:, None]
    an = np.linspace(0, np.pi, seg)
    ring = [P + B * (rad * np.cos(a))[:, None] + N * (rad * .75 * np.sin(a))[:, None] for a in an]
    ring += [P - B * rad[:, None] * .9 - N * 3e-4, P + B * rad[:, None] * .9 - N * 3e-4]
    k = len(ring); V = np.stack(ring, 1).reshape(-1, 3); n = len(P)
    F = [[i * k + j, i * k + (j + 1) % k, (i + 1) * k + (j + 1) % k, (i + 1) * k + j] for i in range(n - 1) for j in range(k)]
    return V, np.array(F)
