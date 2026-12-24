"""Weather on the car: one call per frame. See CAR_WEATHER_API.md.

    cw = car_weather.CarWeather(body, drive, "new-york")     # once per clip, car in the scene
    cw.set(frame)                                            # everything for that clip frame (0-based)
"""
import math
import numpy as np
import bpy
from mathutils import Matrix, Vector
import car_weather_state as cs, car_weather_drive as cd, car_weather_film as film, car_weather_geo as geo, car_weather_spray as sp

LAYERS = ("film", "beads", "runs", "snow", "spray", "exhaust", "wipers", "wing", "lamps", "discs")
SWEEP = 1.55                      # rad, upper limit; shortened if a blade would leave the glass


def _three_keys(o, bf, values):
    """Pose before, at and after the frame, so that the shutter blurs the movement. Replaces the keys of the last call."""
    o.animation_data_clear()
    for i, v in zip((-1, 0, 1), values):
        o.rotation_mode = v[0]
        if v[0] == "QUATERNION":
            o.rotation_quaternion = v[1]; o.keyframe_insert("rotation_quaternion", frame=bf + i)
        else:
            o.rotation_euler = v[1]; o.keyframe_insert("rotation_euler", frame=bf + i)


class _Wipers:
    """Both blades follow the curved glass: for a row of sweep angles the pivot is tilted until the rubber lies on the screen."""
    N = 16

    def __init__(self, body):
        self.sets = []; self.report = {}
        ws = bpy.data.objects.get("P992_Body_Windscreen")
        for s in "RL":
            piv, rub = bpy.data.objects.get("P992_Details_WiperPivot_" + s), bpy.data.objects.get("P992_Details_WiperRubber_" + s)
            if not (piv and rub and ws):
                continue
            if "p992_rest" not in piv:
                piv.rotation_mode = "QUATERNION"; piv["p992_rest"] = list(piv.rotation_quaternion); piv["p992_at"] = list(piv.location)
            rest = Matrix(np.array(_quat(piv["p992_rest"]).to_matrix()).tolist())
            loc = Vector(piv["p992_at"])
            G = ws.matrix_world.inverted() @ body.matrix_world                    # body space to glass space
            kept = rub.data.attributes.get("cw_rest")                             # modelled shape, if a blade was already bent
            pts = [rub.matrix_local @ Vector(v.vector if kept else v.co) for v in (kept.data if kept else rub.data.vertices)]
            low = sorted(pts[:len(pts) // 8 * 8][::8], key=lambda p: p.x)                # one lip point of each 8-point section
            def gap(q):
                """Signed heights of the rubber above the glass, along the pivot's normal; None where it is off the glass."""
                up = (G.to_3x3() @ (rest @ Vector((0, 0, 1)))).normalized(); out = []
                for p in low:
                    w = G @ (loc + q @ p)
                    ok, h, n, _ = ws.ray_cast(w + up * .15, -up, distance=.35)
                    out.append((w - h) @ up if ok else None)
                return out
            table, limit = [], SWEEP
            g0 = [x for x in gap(rest) if x is not None]
            floor = max(min(g0), .0003) if g0 else .0003                          # clearance modelled in the parked pose
            for i in range(self.N + 1):
                a = -SWEEP * i / self.N; spin = rest @ Matrix.Rotation(a, 3, "Z")
                tilt, lift, best = 0.0, 0.0, None
                for _ in range(4):                            # tilt and lift that bring the whole rubber nearest without cutting in
                    g = gap(spin @ Matrix.Rotation(-tilt, 3, "Y"))
                    on = np.array([(x, p.x) for x, p in zip(g, low) if x is not None])
                    if len(on) < .9 * len(low):
                        best = None; break
                    dt = np.linspace(-.12, .12, 241); h = on[:, 0] + dt[:, None] * on[:, 1]
                    k = int(np.argmin(h.max(1) - h.min(1))); lift = floor - h[k].min(); tilt += dt[k]
                    best = (tilt, lift, h[k].max() + lift, on[np.argsort(on[:, 1]), 1], (h[k] + lift - floor)[np.argsort(on[:, 1])])
                if best is None and i:
                    limit = SWEEP * (i - 1) / self.N; break
                table.append(best or (0, 0, 0, np.zeros(1), np.zeros(1)))
            table[0] = (0.0, 0.0, 0.0, np.zeros(1), np.zeros(1))        # parked: exactly as modelled
            # a sprung blade flexes: what is still open between rubber and glass is bent away along the blade
            grid = np.linspace(-.05, max(p.x for p in pts), 40)
            flex = np.array([np.interp(grid, t[3], np.convolve(np.pad(t[4], 2, "edge"), np.ones(5) / 5, "valid")) if len(t[3]) > 5 else 0 * grid for t in table])
            parts = []
            for o in piv.children:
                if o.type == "MESH":
                    c = np.empty(len(o.data.vertices) * 3, np.float32)
                    if "cw_rest" not in o.data.attributes:
                        o.data.vertices.foreach_get("co", c); o.data.attributes.new("cw_rest", "FLOAT_VECTOR", "POINT").data.foreach_set("vector", c)
                    o.data.attributes["cw_rest"].data.foreach_get("vector", c)
                    x = c.reshape(-1, 3)
                    parts.append((o.data, x, 0 * x[:, 0] if "Head" in o.name else np.clip(np.abs(x[:, 0]) / .06, 0, 1) if "Arm" in o.name else 0 * x[:, 0] + 1))
            self.sets.append((piv, rest, np.array([t[:2] for t in table], float), limit, loc, rest @ Vector((0, 0, 1)), grid, flex, parts))
            self.report[s] = dict(sweep_deg=round(math.degrees(limit), 1), lift_mm=round(float(max(t[1] for t in table)) * 1e3, 1), flex_mm=round(float(flex.max()) * 1e3, 1))
        lim = min((q[3] for q in self.sets), default=0)
        self.limit = lim

    def pose(self, bf, u3):
        for piv, rest, tab, _, loc, up, grid, flex, parts in self.sets:
            q, at = [], []
            for u in u3:
                a = u * self.limit; t, l = (float(np.interp(a / SWEEP * self.N, np.arange(len(tab)), tab[:, c])) for c in (0, 1)); at.append(loc + up * l)
                q.append(("QUATERNION", (rest @ Matrix.Rotation(-a, 3, "Z") @ Matrix.Rotation(-t, 3, "Y")).to_quaternion()))
            _three_keys(piv, bf, q)
            for i, x in zip((-1, 0, 1), at):
                piv.location = x; piv.keyframe_insert("location", frame=bf + i)
            k = u3[1] * self.limit / SWEEP * self.N; i = min(int(k), len(flex) - 1); j = min(i + 1, len(flex) - 1)
            bend = flex[i] * (1 - (k - i)) + flex[j] * (k - i)
            for me, c, w in parts:
                v = c.copy(); v[:, 2] -= w * np.interp(c[:, 0], grid, bend); me.vertices.foreach_set("co", v.ravel()); me.update()


def _quat(v):
    from mathutils import Quaternion
    return Quaternion(v)


class CarWeather:
    def __init__(self, body, drive, place, weather=None, previous=None, age=1.0, mouth=180, quality="draft", seed=992, layers=LAYERS, frame0=1, air=None, state=None):
        """body: P992_Body in its rest shape. drive: car_weather_drive.Drive of this clip. previous: weather shown in the place before.
        frame0: Blender frame of clip frame 0. air / state: fixed CarState or Air instead of the table's."""
        self.body, self.drive, self.place, self.weather, self.previous, self.age, self.mouth = body, drive, place, weather, previous, age, mouth
        self.layers, self.seed, self.frame0, self.fixed = set(layers), seed, frame0, (state, air)
        on = self.layers.__contains__
        self.done = film.apply(body) if on("film") or on("discs") else []
        st = [self.at(f)[0] for f in range(0, drive.n, 30)] + [self.at(drive.n - 1)[0]]
        v = float(np.percentile(drive.v, 70))
        need = lambda *k: max(max(getattr(s, q) for q in k) for s in st) > .01
        surf = geo.car_surface(body) if (on("beads") and need("beads", "melt")) or (on("runs") and need("flow", "melt")) or (on("snow") and need("snow")) else None
        self.beads = geo.Beads(surf, body, v, quality, seed) if on("beads") and need("beads", "melt") else None
        self.runs = geo.Runs(surf, body, v, seed, loop_frames=drive.loop_frames) if on("runs") and need("flow", "melt") else None
        self.crust = geo.Crust(surf, body, .006 if quality == "final" else .008) if on("snow") and need("snow") else None
        self.wipers = _Wipers(body) if on("wipers") else None
        for n, x in (("P992_FX_cw_beads", self.beads), ("P992_FX_cw_runs", self.runs), ("P992_FX_cw_snow", self.crust)):
            o = bpy.data.objects.get(n)
            if o and x is None:
                o.hide_render = o.hide_viewport = True
            elif o:
                o.hide_render = o.hide_viewport = False

    def at(self, frame):
        s, a = cs.at(self.place, self.drive.clip, frame, self.weather, self.previous, self.age, self.mouth)
        return self.fixed[0] or s, self.fixed[1] or a

    def _wipe(self, lf):
        j = self.drive.j0
        if self.drive.clip != "loop":                      # the loop's rhythm, but only strokes that begin in the rain
            return cd.wiper(lf, lambda q: self.at(max(q - j, 0))[1], self.fixed[1] or cs.air(self.place, self.weather), self.drive.loop_frames)
        a = self.at(0)[1]
        return cd.wiper(lf % self.drive.loop_frames, lambda q: a, a, self.drive.loop_frames)

    def set(self, frame, state=None, air=None):
        """Put the car in its state for clip frame `frame`. Depends on nothing but the arguments."""
        s, a = self.at(frame); s, a = state or s, air or a
        dr, bf, on, ob = self.drive, self.frame0 + frame, self.layers.__contains__, bpy.data.objects
        lf = dr.j0 + frame
        if dr.clip == "loop":
            lf %= dr.loop_frames; frame %= dr.n
        info = {"state": s, "air": a, "speed": round(dr.speed(frame), 2)}
        if on("film"):
            film.set_state(s)
        if self.beads:
            self.beads.update(s.beads, s.melt, cd.wiper_period(a) is not None); info["beads"] = self.beads.n
        if self.runs:
            info["runs"] = self.runs.update(s.flow, s.melt, lf)["p992_streams"]
        if self.crust:
            self.crust.update(s.snow); info["snow_verts"] = len(self.crust.p)
        if on("spray"):
            info["spray"] = {k: round(v, 2) for k, v in sp.update(dr, frame, a, self.body, seed=self.seed).items()}
        if on("exhaust"):
            info.update(sp.exhaust(dr, frame, a, self.body))
        if self.wipers:
            u = [self._wipe(lf + i) for i in (-1, 0, 1)]; self.wipers.pose(bf, u); info["wiper"] = round(u[1], 3); info["wiper_fit"] = self.wipers.report
        h = ob.get("P992_WingHinge")
        if on("wing") and h:
            w = [dr.wing(frame + i) for i in (-1, 0, 1)]
            _three_keys(h, bf, [("XYZ", (-x, 0, 0)) for x in w]); info["wing_deg"] = round(math.degrees(w[1]), 1)
        if on("lamps") and dr.l is not None:
            import lights
            lights.set_state(indicator_l=dr._at(dr.l, frame), indicator_r=dr._at(dr.r, frame), brake=dr._at(dr.brake, frame), high_stop=dr._at(dr.brake, frame))
        if on("discs"):
            f, r = dr.heat(frame); g = .15 + .85 * a.night
            for w, x in (("FL", f), ("FR", f), ("RL", r), ("RR", r)):
                o = ob.get("P992_Wheels_Disc_" + w)
                if o:
                    o["p992_heat"] = float(x * g); o.update_tag()
            info["heat"] = (round(f, 2), round(r, 2))
        return info
