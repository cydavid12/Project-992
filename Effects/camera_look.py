"""The behaviour of one real cinema camera and lens, the same in all ten places. See CAMERA_LOOK_API.md.

    import camera_look
    look = camera_look.CameraLook(scene, cam, "loop.npz", light="day")    # once, after Motion's apply and the sky; scene linear, before the view transform
    look.set(f)                                                # last in scene.frame(f), after the exposure is set

Grain is not in the render: the pipeline makes every second frame from its neighbours, which would smear it. `grain(picture, f)` adds it to finished frames.
"""
import math, os, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path: sys.path.append(HERE)
LOOP, TAU, GROUP = 60., 2 * math.pi, "P992_CameraLook"

# vibration: 1 = about 1 pixel rms at 20 m/s in the 2560 picture. fstop on a 36 mm wide sensor. bloom, halation: share of light above `knee` spread by glass and film.
# vignette: light lost in the corner. chroma: red-blue shift in the corner, pixels at 2560. grain: rms in 8-bit steps at middle grey. shimmer: hot air, pixels at 2560
# film: 1 = the response of real cameras (below) in front of AgX. veil: share of ALL light the glass spreads over the picture. knee and film work on exposed light.
# warm: white balance, stops of red over blue (minus is cooler); snow is set for the blue shade that fills such pictures
# shutter: part of a rendered frame (None leaves the scene's). distort: barrel (+) distortion at the corner, share of the radius; off, because the frame interpolation assumes a straight lens
NEUTRAL = dict(vibration=1., fstop=11., blades=9, bloom=.055, halation=.035, knee=4., veil=.02, vignette=.17, chroma=.9, grain=.7, shimmer=0., film=1., warm=0., shutter=None, distort=0.)
OFF = dict(vibration=0., fstop=None, blades=0, bloom=0., halation=0., knee=4., veil=0., vignette=0., chroma=0., grain=0., shimmer=0., film=0., warm=0., shutter=None, distort=0.)
LIGHTS = dict(day={}, coast={}, overcast=dict(grain=.8), snow=dict(grain=.6, vignette=.12, warm=.25), golden=dict(grain=.9, veil=.03, fstop=8.), twilight=dict(grain=1.3, veil=.025, fstop=5.6), night=dict(grain=1.8, veil=.025, fstop=5.6, vignette=.2))
# Film response, fitted to 13 raw photographs with the camera's own picture beside them: at each brightness (stops from middle grey) the colour that AgX loses and the light it dulls (stops)
FILM_AT, FILM_COLOUR, FILM_LIGHT, FILM_POWER = (-4., -2., 0., 1.5, 3., 5.), (-.3, .2, .15, .7, 1.3, 1.), (0., 0., 0., .1, .65, .6), .55
# sensor noise by picture level (0..255), measured in smooth parts of real photographs: strong in the dark tones, nearly none in a bright sky
NOISE_AT, NOISE = (0, 16, 48, 80, 112, 144, 176, 208, 240, 255), (.3, .9, 1., 1., .95, .8, .5, .3, .12, 0.)


# ------------------------------------------------------------------ plain Python
def shake(t, speed, heave=0., amount=1.):
    """Rotation of the camera in radians (pitch, roll, yaw) at loop time t: damped mount on a moving car, below 6 Hz, closing over 60 s."""
    t, v = np.asarray(t, float), np.clip(np.asarray(speed, float) / 20, 0, 2); g = np.random.default_rng(992); out = []
    for ax, k in enumerate((1., .55, .8)):
        fast, slow = np.zeros_like(t), np.zeros_like(t)
        for lo, hi, n, acc in ((1.1, 5.6, 14, "f"), (.08, .5, 6, "s")):
            for f in np.exp(g.uniform(math.log(lo), math.log(hi), n)):
                q = np.sin(TAU * (round(f * LOOP) / LOOP * t + g.random())) * math.sqrt(2 / n)
                if acc == "f": fast += q * (1.6 / max(f, 1.6)) ** .7
                else: slow += q
        out.append(k * (fast * .00036 * v ** .9 + slow * .00030 * (.15 + .85 * np.minimum(v, 1))))
    out[0] = out[0] + .10 * np.asarray(heave, float); return amount * np.stack(out, -1)


def adapt(target, brighter=1.3, darker=.55, fps=30, loop=True):
    """Exposure that follows `target` (stops, one value per frame) like a careful operator: slower when it opens up than when it closes. With loop the end meets the start."""
    x = np.asarray(target, float); y = float(x[0]) if not loop else float(x[-1]); out = np.empty(len(x))
    for _ in range(3 if loop else 1):
        for i, v in enumerate(x): y += (v - y) * (1 - math.exp(-1 / (fps * (brighter if v > y else darker)))); out[i] = y
    return out


_TILES = {}


def grain(rgb, f, amount=NEUTRAL["grain"], loop=1800):
    """Film grain on a finished display picture (uint8, uint16 or 0..1 float; h, w, 3). Same frame number, same grain; loop frame 1800 = 0.
    About 1.5 pixels wide at 2560, strongest in the dark tones and nearly gone in a bright sky as in real photographs, mostly shared by the three colours: cheap to encode.
    amount: LIGHTS[light].get("grain", NEUTRAL["grain"])."""
    a = np.asarray(rgb); top = {np.dtype(np.uint8): 255., np.dtype(np.uint16): 65535.}.get(a.dtype, 1.)
    if amount <= 0: return a
    h, w = a.shape[:2]; f = int(f) % loop; n = 1024
    if "n" not in _TILES:
        g = np.random.default_rng(7); q = g.normal(size=(4, n, n)).astype(np.float32); F = np.fft.rfft2(q); fy, fx = np.fft.fftfreq(n)[:, None], np.fft.rfftfreq(n)[None]; r2 = fx * fx + fy * fy
        q = np.fft.irfft2(F * np.exp(-r2 * 2 * (math.pi * .62) ** 2) * (1 - .8 * np.exp(-r2 / .0009)), s=(n, n)).astype(np.float32); _TILES["n"] = q / q.std(axis=(1, 2), keepdims=True)
    g = np.random.default_rng([31, f]); T = _TILES["n"]; k = g.permutation(4); s = g.integers(0, n, 8); tile = lambda i: np.roll(T[k[i]], (int(s[2 * i]), int(s[2 * i + 1])), (0, 1))
    rep = (h // n + 1, w // n + 1); L, c = np.tile(tile(0), rep)[:h, :w], np.stack([np.tile(tile(i), rep)[:h, :w] for i in (1, 2, 3)], -1); x = a.astype(np.float32) / top; y = x @ np.array([.21, .72, .07], np.float32)
    env = np.interp(y * 255, NOISE_AT, NOISE).astype(np.float32); x = x + (amount / 255 * env)[..., None] * (.93 * L[..., None] + .37 * c)
    x = np.clip(x, 0, 1) * top; return x.astype(a.dtype) if top == 1 else np.round(x).astype(a.dtype)


def film(x, amount=1.):
    """The film response in numbers, the same as the compositor chain: x is exposed scene light (0.18 = middle grey), to be followed by AgX, Medium High Contrast."""
    x = np.asarray(x, np.float32); Y = np.maximum(x @ np.array([.2126, .7152, .0722], np.float32), 1e-6); e = np.log2(Y / .18); mx = np.maximum(x.max(-1), 1e-6); s = np.clip((mx - x.min(-1)) / mx, 0, 1)
    k = 1 + amount * np.interp(e, FILM_AT, FILM_COLOUR) * (1 - s) ** FILM_POWER; return (np.maximum(Y[..., None] + (x - Y[..., None]) * k[..., None], 0) * 2 ** (amount * np.interp(e, FILM_AT, FILM_LIGHT))[..., None]).astype(np.float32)


# ------------------------------------------------------------------ Blender
class CameraLook:
    """track: Motion's npz of the clip, for vibration and focus. t0: loop frame at clip frame 0 (arrival 360). Any value of NEUTRAL can be passed by name; look=OFF switches all off."""

    def __init__(self, scene, cam, track=None, frame0=1, t0=0, look=None, focus=None, light="day", **over):
        self.sc, self.cam, self.f0, self.t0 = scene, cam, frame0, t0; self.k = {**NEUTRAL, **LIGHTS[light], **(look or {}), **over}; bad = set(self.k) - set(NEUTRAL); assert not bad, f"unknown: {bad}"
        d = dict(np.load(track)) if track else None; self.focus = focus; self.d = d
        if d is not None and self.k["vibration"] > 0: self._shake(d)
        if d is not None and focus is None:                      # the tail of the car, where the eye rests
            self.fx = (d["frame"], np.sqrt((d["cam_x"] - d["x"]) ** 2 + (d["cam_y"] - d["y"]) ** 2 + (d["cam_z"] - d["z"] - .7) ** 2) - .95)
        if self.k["shutter"]: scene.render.use_motion_blur, scene.render.motion_blur_shutter = True, self.k["shutter"]
        self.group = self._chain(); self.on = True

    def _shake(self, d):
        from apply import _key
        f = np.arange(math.floor(d["frame"][0]), math.ceil(d["frame"][-1]) + .1, .5); a = shake((f + self.t0) / 30, np.interp(f, d["frame"], d["v"]), np.interp(f, d["frame"], d["heave"]), self.k["vibration"]); self.cam.delta_rotation_euler = (0, 0, 0); _key(self.cam, "ChaseCam", f + self.f0, a, "delta_rotation_euler")

    def _chain(self):
        import bpy
        from nodes import S, value, combine, xyz
        k, sc = self.k, self.sc
        if not any(k[q] for q in ("bloom", "halation", "veil", "vignette", "chroma", "shimmer", "film", "warm", "distort")): return None
        old = sc.compositing_node_group; g = bpy.data.node_groups.new(GROUP, "CompositorNodeTree"); g.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor"); N, L = g.nodes, g.links.new
        rl = N.new("CompositorNodeRLayers"); rl.scene = sc; img = rl.outputs["Image"]
        if old is not None and not old.name.startswith(GROUP):    # keep an earlier chain (haze) in front of the lens
            n = N.new("CompositorNodeGroup"); n.node_tree = old; img = n.outputs[0]
        for q, v in dict(W=2560, H=1664, ox=0, oy=0, horizon=832, z1=0, z2=0, w=0, gain=1).items(): value(g, q, v)
        V = lambda q: S(g, N[q].outputs[0]); ic = N.new("CompositorNodeImageCoordinates"); L(rl.outputs["Image"], ic.inputs[0]); x, y, _ = xyz(g, ic.outputs["Pixel"]); x, y = x + V("ox"), y + V("oy"); px = V("W") / 2560.0
        cx, cy = x - V("W") * .5, y - V("H") * .5; r2 = (cx * cx + cy * cy) / ((V("W") * V("W") + V("H") * V("H")) * .25)

        def shift(sock, dx, dy):
            n = N.new("CompositorNodeDisplace"); n.inputs["Interpolation"].default_value = "Bilinear"
            for e in ("Extension X", "Extension Y"): n.inputs[e].default_value = "Extend"
            L(sock, n.inputs["Image"]); L(combine(g, dx, dy, 0.), n.inputs["Displacement"]); return n.outputs[0]
        if k["shimmer"] > 0:
            sc.view_layers[0].use_pass_z = True; z = S(g, rl.outputs["Depth"]); far = z.smooth(40., 150.); band = (y - V("horizon")) / (V("H") * .022); m = far * (-(band * band)).exp() * k["shimmer"] * px
            def n2(ph):
                o = []
                for q in ("z1", "z2"): t = N.new("ShaderNodeTexNoise"); t.inputs["Scale"].default_value = 1.; t.inputs["Detail"].default_value = 2.; L(combine(g, x / px * .020 + ph, y / px * .055 - V(q) * 1.7, V(q)), t.inputs["Vector"]); o.append(S(g, t.outputs[0]) - .5)
                return (o[0] * (1.0 - V("w")) + o[1] * V("w")) * 5.0
            img = shift(img, n2(0.) * m, n2(71.) * m)
        clean = img

        c = N.new("CompositorNodeSeparateColor"); L(clean, c.inputs[0]); o = N.new("CompositorNodeCombineColor"); [L((S(g, c.outputs[i]) * V("gain")).s, o.inputs[i]) for i in range(3)]; clean = o.outputs[0]     # exposed light

        def glare(size, tint, amount, knee=k["knee"]):
            n = N.new("CompositorNodeGlare"); L(clean, n.inputs["Image"])
            for a, v in (("Type", "Bloom"), ("Quality", "High"), ("Threshold", knee), ("Highlights Threshold", knee), ("Smoothness", .35), ("Clamp", True), ("Maximum", 60. if knee else 400.), ("Strength", 1.), ("Size", size), ("Tint", (*tint, 1))):
                q = n.inputs.get(a)
                if q is not None: q.default_value = v
            c = N.new("CompositorNodeSeparateColor"); L(n.outputs["Glare"], c.inputs[0]); return [S(g, c.outputs[i]) * amount * tint[i] for i in range(3)]
        c = N.new("CompositorNodeSeparateColor"); L(clean, c.inputs[0]); rgb = [S(g, c.outputs[i]) for i in range(3)]
        if k["veil"]: rgb = [a * (1.0 - k["veil"]) + b for a, b in zip(rgb, glare(.9, (1., 1., 1.), k["veil"], 0.))]     # no threshold: real glass lifts the dark parts beside a bright sky or lamp
        if k["bloom"]: rgb = [a + b for a, b in zip(rgb, glare(.55, (1., 1., 1.), k["bloom"]))]
        if k["halation"]: rgb = [a + b for a, b in zip(rgb, glare(.22, (1., .30, .08), k["halation"]))]
        if k["distort"]:
            e = (r2 - 1.0) * k["distort"]; rgb = [S(g, self._float(g, shift(a.s, cx * e * -1.0, cy * e * -1.0))) for a in rgb]
        if k["chroma"]:                                          # lateral colour: red a little larger, blue a little smaller, nothing in the middle
            e = r2 * (px * k["chroma"]) / ((V("W") * V("W") + V("H") * V("H")).sqrt() * .5)
            for i, s in ((0, -1.), (2, 1.)): rgb[i] = S(g, self._float(g, shift(rgb[i].s, cx * e * s, cy * e * s)))
        if k["vignette"]: v = 1.0 - r2 * (1.0 - r2 * .22) * (k["vignette"] / .78); rgb = [a * v for a in rgb]
        if k["warm"]: rgb = [rgb[0] * 2 ** (k["warm"] / 2), rgb[1], rgb[2] * 2 ** (-k["warm"] / 2)]
        if k["film"]:
            Y = (rgb[0] * .2126 + rgb[1] * .7152 + rgb[2] * .0722).max(1e-6); st = (Y / .18)._op("LOGARITHM", 2.); mx = rgb[0].max(rgb[1]).max(rgb[2]).max(1e-6); sat = ((mx - rgb[0].min(rgb[1]).min(rgb[2])) / mx).sat()
            def table(v):                                        # straight lines between the fitted points
                out = value(g, "t", v[0] * k["film"])
                for x0, x1, y0, y1 in zip(FILM_AT, FILM_AT[1:], v, v[1:]):
                    if y1 != y0: out = out + ((st - x0) / (x1 - x0)).sat() * ((y1 - y0) * k["film"])
                return out
            kc = 1.0 + table(FILM_COLOUR) * (1.0 - sat) ** FILM_POWER; kl = (table(FILM_LIGHT) * math.log(2)).exp(); rgb = [(Y + (a - Y) * kc).max(0.) * kl for a in rgb]
        rgb = [a / V("gain") for a in rgb]
        o = N.new("CompositorNodeCombineColor"); [L(a.s, o.inputs[i]) for i, a in enumerate(rgb)]; out = N.new("NodeGroupOutput"); L(o.outputs[0], out.inputs[0]); sc.compositing_node_group = g; sc.render.use_compositing = True; return g

    @staticmethod
    def _float(g, sock):
        n = g.nodes.new("CompositorNodeSeparateColor"); g.links.new(sock, n.inputs[0]); return n.outputs[0]

    def set(self, f):
        """Focus and the values that depend on frame, exposure and picture size. Vibration is keyed. Call last: after the camera is in place and the exposure is set."""
        from nodes import set_values
        k, c, r = self.k, self.cam.data, self.sc.render
        if k["fstop"]:
            d = self.focus or (float(np.interp(f, *self.fx)) if self.d is not None else 6.); t = (f + self.t0) / 30; c.dof.use_dof = True; c.dof.focus_distance = max(.5, d * (1 + .006 * math.sin(TAU * t * 7 / LOOP) + .004 * math.sin(TAU * t * 17 / LOOP + 1)))
            c.dof.aperture_fstop, c.dof.aperture_blades, c.dof.aperture_ratio = k["fstop"], k["blades"], 1.
        if self.group is None: return
        W, H = r.resolution_x * r.resolution_percentage / 100, r.resolution_y * r.resolution_percentage / 100; crop = r.use_border and r.use_crop_to_border; m = self.cam.matrix_world; pitch = math.asin(max(-1., min(1., -m[2][2]))); foc = W / 2 / math.tan(c.angle_x / 2); t = ((f + self.t0) / 30) % LOOP
        set_values(self.group, W=W, H=H, ox=math.floor(r.border_min_x * W) if crop else 0, oy=math.floor(r.border_min_y * H) if crop else 0, horizon=H / 2 - math.tan(pitch) * foc - c.shift_y * W, z1=t * 2.4, z2=(t - LOOP) * 2.4, w=t / LOOP, gain=2. ** self.sc.view_settings.exposure)

    def switch(self, on):
        """Lens and film part on or off; vibration and focus stay as they were keyed."""
        self.sc.render.use_compositing = bool(on) and self.group is not None


if __name__ == "__main__":                                       # python3 Effects/camera_look.py IN.png OUT.png FRAME [AMOUNT]
    from PIL import Image
    Image.fromarray(grain(np.asarray(Image.open(sys.argv[1]).convert("RGB")), int(sys.argv[3]), *map(float, sys.argv[4:5]))).save(sys.argv[2])
