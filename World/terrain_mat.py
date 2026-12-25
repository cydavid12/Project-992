"""Terrain shading: graded CC0 scans + procedural variation, blended by the mesh masks and the height of each layer.
On a road lap every texture lattice and noise field is fitted to the lap step, so the surface repeats exactly once per lap."""
import json, math, os, zlib
import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.environ.get("P992_TERRAIN_TEX") or os.path.join(HERE, "..", "cache", "terrain")
# target linear albedo per layer, (near scan, far scan); near/far tile sizes come from the scan itself
_L = dict(rock=("rock_face_03", "marble_cliff_05"), grass=("forrest_ground_01", "aerial_grass_rock"), scree=("rocks_ground_01", "aerial_rocks_01"),
          sand=("sand_01", "aerial_beach_01"), moss=("forrest_ground_01", "aerial_grass_rock"), snow=("snow_02", "aerial_beach_01"))
_A = dict(rock=(.185, .175, .165), grass=(.075, .098, .026), scree=(.20, .19, .172), sand=(.36, .30, .21), moss=(.105, .118, .030), snow=(.80, .83, .87))
LOOK = {"alpine": {}, "norway": dict(rock=(.135, .135, .135), grass=(.060, .078, .022), moss=(.085, .085, .030), scree=(.15, .148, .14)),
        "iceland": dict(rock=(.060, .056, .052), scree=(.062, .056, .050), grass=(.105, .108, .034), moss=(.120, .135, .032), sand=(.030, .029, .028)),
        "lava": dict(rock=(.036, .034, .033), scree=(.034, .031, .029), grass=(.12, .115, .042), moss=(.155, .165, .058), sand=(.026, .025, .025)),
        "limestone": dict(rock=(.40, .365, .30), scree=(.36, .32, .26), grass=(.085, .090, .033), sand=(.40, .34, .25)),
        "desert": dict(rock=(.30, .19, .115), scree=(.40, .27, .165), sand=(.50, .315, .165)), "snow": dict(rock=(.12, .12, .125)),
        "tropical": dict(sand=(.58, .51, .40), grass=(.075, .115, .028), rock=(.25, .235, .20)), "floating": dict(rock=(.30, .275, .23)), "urban": dict(grass=(.06, .09, .025))}
SCANS = {"lava": dict(rock=("dark_rock", "marble_cliff_05")), "iceland": dict(rock=("lichen_rock", "marble_cliff_05")), "norway": dict(rock=("lichen_rock", "marble_cliff_05"))}
_INFO = {}


def info(f):
    if not _INFO:
        for a in json.load(open(os.path.join(HERE, "terrain_sources.json")))["assets"]:
            _INFO[a["file"]] = a
    return _INFO[f]


class NT:
    """Terse node builder. Sockets or numbers go in, sockets come out."""
    def __init__(self, tree):
        self.t = tree; self.n = tree.nodes; self.x = 0

    def __call__(self, kind, out=0, props=None, **inp):
        nd = self.n.new(kind); self.x += 1; nd.location = (self.x % 40 * 180, -(self.x // 40) * 260)
        for k, v in (props or {}).items():
            setattr(nd, k, v)
        for k, v in inp.items():
            self.set(nd.inputs[int(k[1:])] if k[0] == "_" and k[1:].isdigit() else nd.inputs[k.replace("_", " ")], v)
        return nd if out is None else nd.outputs[out]

    def set(self, sock, v):
        if isinstance(v, bpy.types.NodeSocket):
            self.t.links.new(v, sock)
        elif v is not None:
            if hasattr(sock.default_value, "__len__") and len(sock.default_value) == 4 and len(v) == 3:
                v = (*v, 1)
            sock.default_value = v

    def m(self, op, a, b=None, c=None, clamp=False):
        return self("ShaderNodeMath", 0, dict(operation=op, use_clamp=clamp), _0=a, _1=b, _2=c)

    def add(self, a, b): return self.m("ADD", a, b)
    def sub(self, a, b): return self.m("SUBTRACT", a, b)
    def mul(self, a, b): return self.m("MULTIPLY", a, b)

    def ramp(self, x, a, b, lo=0.0, hi=1.0):
        return self("ShaderNodeMapRange", 0, dict(interpolation_type="SMOOTHSTEP"), _0=x, _1=a, _2=b, _3=lo, _4=hi)

    def lerp(self, f, a, b):
        return self("ShaderNodeMix", 0, None, _0=f, _2=a, _3=b)

    def col(self, f, a, b, mode="MIX"):
        return self("ShaderNodeMix", 2, dict(data_type="RGBA", blend_type=mode), _0=f, _6=a, _7=b)

    def v(self, op, a, b=None, out=0):
        return self("ShaderNodeVectorMath", out, dict(operation=op), _0=a, _1=b)

    def scale(self, a, s):
        nd = self("ShaderNodeVectorMath", None, dict(operation="SCALE"), _0=a); self.set(nd.inputs["Scale"], s); return nd.outputs[0]

    def attr(self, name):
        return self("ShaderNodeAttribute", 2, dict(attribute_name=name))


class Coords:
    """Lookup positions. Without a lap: plain metres. With one: lattices and noise that close after `step`."""
    def __init__(self, nt, step=None):
        self.nt = nt; self.p = nt("ShaderNodeTexCoord", "Object")
        self.L = math.hypot(*step) if step is not None else None
        if self.L:
            self.al = math.atan2(step[1], step[0]); R = self.L / math.tau
            q = nt("ShaderNodeSeparateXYZ", None, None, _0=nt("ShaderNodeVectorRotate", 0, dict(rotation_type="Z_AXIS"), Vector=self.p, Angle=-self.al))
            th = nt.m("DIVIDE", q.outputs[0], R)
            self.cyl = nt("ShaderNodeCombineXYZ", 0, None, _0=nt.mul(nt.m("COSINE", th), R), _1=nt.mul(nt.m("SINE", th), R), _2=q.outputs[1]); self.z = q.outputs[2]

    def lattice(self, size, turn):
        """Texture vector for tiles of about `size` metres turned by about `turn` radians."""
        ang = turn
        if self.L:
            m, n = round(self.L / size * math.cos(self.al - turn)), round(self.L / size * math.sin(self.al - turn))
            size = self.L / max(math.hypot(m, n), 1); ang = self.al - math.atan2(n, m)
        c, s = math.cos(ang) / size, math.sin(ang) / size
        nt = self.nt
        return nt.scale(nt("ShaderNodeVectorRotate", 0, dict(rotation_type="Z_AXIS"), Vector=self.p, Angle=-ang), 1 / size)

    def noise(self, wl, detail=4.0, rough=.55, squash=1.0, seed=0.0, dist=0.0):
        """fBm 0..1 with features of about wl metres; squash > 1 stretches it up the slope."""
        nt = self.nt; z = (1 / wl) / squash
        if self.L:
            return nt("ShaderNodeTexNoise", 0, dict(noise_dimensions="4D"), Vector=nt.scale(self.cyl, 1 / wl), W=nt.add(nt.mul(self.z, z), seed), Scale=1.0, Detail=detail, Roughness=rough, Distortion=dist)
        v = nt("ShaderNodeVectorMath", 0, dict(operation="MULTIPLY_ADD"), _0=self.p, _1=(1 / wl, 1 / wl, z), _2=(seed * 7.3, seed * 3.1, seed))
        return nt("ShaderNodeTexNoise", 0, None, Vector=v, Scale=1.0, Detail=detail, Roughness=rough, Distortion=dist)


def image(nt, name, m, vec, box, far=False):
    f = f"{name}_{m}" + (("_1k.png" if far else "_2k.png") if m == "h" else "_1k.jpg" if far else ".jpg"); path = os.path.join(CACHE, f)
    if not os.path.exists(path):
        raise FileNotFoundError(f"{path}: run python3 World/terrain_fetch_assets.py")
    img = bpy.data.images.load(path, check_existing=True)
    img.colorspace_settings.name = "sRGB" if m == "d" else "Non-Color"
    return nt("ShaderNodeTexImage", 0, dict(image=img, projection="BOX" if box else "FLAT", projection_blend=.35 if box else 0), Vector=vec)


def grade(nt, col, f, target, keep=.55):
    """Scan colour divided by its mean, times the wanted albedo. keep: how much of the scan's own hue variation stays."""
    mean = info(f)["mean"]; r = nt("ShaderNodeVectorMath", 0, dict(operation="DIVIDE"), _0=col, _1=mean)
    g = nt.v("DOT_PRODUCT", r, (.3, .5, .2), 1); r = nt.col(keep, g, r)
    return nt.v("MULTIPLY", r, target)


def material(style="alpine", step=None, far=None, origin=(0, 0, 0)):
    """far: terrain_far.Far maps that take over between 300 and 800 m from the road."""
    name = f"P992_Terrain_{style}" + (f"_{zlib.crc32(repr([round(float(q), 3) for q in step[:2]]).encode()):08x}" if step is not None else "")
    if far is not None:
        name += f"_{zlib.crc32(repr([far.maps['m'], tuple(origin)]).encode()):08x}"
    old = bpy.data.materials.get(name)
    if old:
        return old
    mat = bpy.data.materials.new(name); mat.use_nodes = True; t = mat.node_tree; t.nodes.clear(); nt = NT(t); C = Coords(nt, step)
    alb = {**_A, **LOOK[style]}; scans = {**_L, **SCANS.get(style, {})}
    dist = nt("ShaderNodeCameraData", 2); near = nt.ramp(dist, 25, 220, 1, 0); mid = nt.ramp(dist, 1500, 6000, 1, .35)
    n_mid, n_big, n_fine = C.noise(23, 5, .6, seed=1), C.noise(160, 4, .55, seed=2), C.noise(1.7, 4, .6, seed=3)
    nz = nt("ShaderNodeSeparateXYZ", 2, None, _0=nt("ShaderNodeNewGeometry", 1))
    A = {k: nt.attr(k) for k in ("rock", "scree", "sand", "moss", "grass", "snow", "wet")}
    un = nt.m("DIVIDE", 1.0, nt.m("MAXIMUM", nt.sub(1.0, A["wet"]), .5)); wet = nt.mul(A["wet"], 2.0)
    order = [k for k in ("rock", "scree", "sand", "grass", "moss", "snow") if k in ("rock", "scree") or _used(style, k)]
    col = hgt = total = None
    for i, k in enumerate(order):
        a, b = scans[k]; box = k in ("rock", "scree"); s = info(a + "_d.jpg")["size_m"]; S = info(b + "_d.jpg")["size_m"]
        if k == "snow":
            S = 9.0
        if k == "sand":
            S = 6.0 if style == "desert" else 11.0
        if k == "rock":
            s *= 1.35; S *= 1.7
        v1, v2, v3 = C.lattice(s, .21 + .1 * i), C.lattice(s * (1.55 if k == 'scree' else 2.9), -.27 + .07 * i), C.lattice(S, .12 - .06 * i)
        h1, h2, h3 = image(nt, a, "h", v1, box), image(nt, a, "h", v2, box), image(nt, b, "h", v3, box, True)
        c1, c2, c3 = (grade(nt, image(nt, q, "d", v, box, w), q + "_d.jpg", (1, 1, 1)) for q, v, w in ((a, v1, False), (a, v2, False), (b, v3, True)))
        pick = nt.ramp(nt.add(n_fine, nt.mul(nt.sub(n_mid, .5), .8)), .44, .58)       # two scales of the scan trade places: no repeat to follow
        c = nt.col(near, (1, 1, 1), nt.col(pick, c1, c2)); fw = {"rock": .85, "scree": .7, "snow": .25, "sand": .5}.get(k, .75)
        c = nt.v("MULTIPLY", c, nt.col(nt.mul(mid, fw), (1, 1, 1), c3))
        c = nt.v("MULTIPLY", c, alb[k])
        amp = {"rock": (.16, .55), "scree": (.075, .5), "sand": (.010, .07), "grass": (.045, .16), "moss": (.07, .30), "snow": (.018, .05)}[k]
        sd = lambda q: info(q + "_h.jpg")
        hn = nt.mul(nt.sub(nt.lerp(pick, h1, h2), sd(a)["mean"][0]), nt.mul(near, amp[0])); hf = nt.mul(nt.sub(h3, sd(b)["mean"][0]), amp[1])
        h = nt.add(hn, hf); rel = nt.lerp(near, h3, nt.lerp(pick, h1, h2))
        if k == "rock":                                                              # beds, stains, lichen
            bed = C.noise(300, 4, .62, squash=.13, seed=5, dist=.35); streak = C.noise(4.5, 5, .6, squash=9, seed=6); steep = nt.ramp(nz, .75, .35)
            c = nt.v("MULTIPLY", c, nt("ShaderNodeMix", 1, dict(data_type="VECTOR"), _0=nt.ramp(bed, .32, .68), _4=(.70, .71, .75), _5=(1.28, 1.24, 1.17)))
            c = nt.scale(c, nt.lerp(steep, 1.0, nt.ramp(streak, .34, .62, .70, 1.08)))
            if style in ("alpine", "norway", "iceland", "floating"):
                c = nt.col(nt.mul(nt.ramp(nt.add(nt.mul(n_fine, .5), nt.mul(n_mid, .5)), .52, .66), .45), c, (.115, .115, .062))
            h = nt.add(h, nt.mul(nt.ramp(bed, .42, .55), .6 if style not in ("lava",) else .05))
        elif k in ("grass", "moss"):
            dry = nt.ramp(nt.add(nt.mul(n_mid, .6), nt.mul(n_big, .4)), .36, .64); hue = tuple(alb[k][j] * f for j, f in enumerate((1.75, 1.12, 1.15)))
            c = nt.col(nt.mul(dry, .62), c, nt.v("MULTIPLY", nt.v("DIVIDE", c, alb[k]), hue)); c = nt.scale(c, nt.ramp(n_big, .3, .7, .78, 1.2))
            h = nt.add(h, nt.mul(n_fine, .10))
        elif k == "sand":
            if style in ("desert", "tropical", "lava", "iceland"):                   # wind ripples, bent by slow noise
                w = nt.add(nt("ShaderNodeSeparateXYZ", 0, None, _0=C.lattice(.115 if style == "desert" else .16, .35 - math.pi / 2 if style != "desert" else .35)), nt.mul(nt.sub(C.noise(2.2, 3, .5, seed=8), .5), 7.0))
                rip = nt.m("PINGPONG", w, .5); h = nt.add(h, nt.mul(nt.mul(nt.ramp(rip, .0, .5), nt.ramp(n_mid, .36, .55)), nt.mul(nt.ramp(dist, 12, 90, 1, 0), .010)))
            c = nt.scale(c, nt.ramp(n_mid, .3, .7, .90, 1.08))
        elif k == "scree":
            c = nt.scale(c, nt.ramp(n_mid, .3, .7, .80, 1.18))
        if col is None:
            col, hgt, total = c, h, A[k]
        else:
            total = nt.add(total, A[k]); f = nt.m("DIVIDE", A[k], nt.m("MAXIMUM", total, 1e-4))
            edge = nt.add(nt.mul(nt.sub(prev, .5), -.75 if k in ("grass", "moss", "sand", "snow") else .5), nt.mul(nt.sub(n_fine, .5), .8))
            f = nt.ramp(nt.add(f, nt.mul(edge, nt.mul(nt.mul(f, nt.sub(1.0, f)), 4.0))), .30, .70)
            col = nt.col(f, col, c); hgt = nt.lerp(f, hgt, h)
        prev = rel
        if k == "snow":
            snow_f = f
    rough = nt.ramp(n_fine, .3, .7, .86, .97)
    if "snow" in order:
        rough = nt.lerp(snow_f, rough, .55)
    damp = nt.ramp(nt.add(wet, nt.mul(nt.sub(n_mid, .5), .5)), .15, .8)
    col = nt.v("MULTIPLY", col, nt("ShaderNodeMix", 1, dict(data_type="VECTOR"), _0=damp, _4=(1, 1, 1), _5=(.40, .41, .42))); rough = nt.lerp(damp, rough, .28)
    bump = nt("ShaderNodeBump", 0, None, Strength=.85, Distance=1.0, Height=hgt)
    bs = nt("ShaderNodeBsdfPrincipled", None, None, Base_Color=col, Roughness=rough, IOR=1.42, Normal=bump)
    bs.inputs["Specular IOR Level"].default_value = .35
    if style == "snow" or "snow" in order:
        nt.set(bs.inputs["Subsurface Weight"], nt.mul(snow_f, .0))
    surf = bs.outputs[0]
    if far is not None:                                              # two closures: Cycles evaluates only the one that counts
        import terrain_far
        fc, fr, fn = terrain_far.shade(nt, far, origin); w = nt.ramp(nt.attr("road_d"), 300, 800)
        surf = nt("ShaderNodeMixShader", 0, None, _0=w, _1=surf, _2=nt("ShaderNodeBsdfPrincipled", 0, None, Base_Color=fc, Roughness=fr, Normal=fn, Specular_IOR_Level=.25))
    out = nt("ShaderNodeOutputMaterial", None, None, Surface=surf); mat.displacement_method = "BUMP"
    return mat


def _used(style, k):
    if k == "sand":
        return style in ("desert", "tropical", "iceland", "lava", "limestone")
    if k == "moss":
        return style in ("norway", "iceland", "lava")
    if k == "snow":
        return style in ("alpine", "norway", "iceland", "snow")
    return style != "desert"


def cover(kind, style):
    """Material of loose stones and grass tufts, matched to the ground colours."""
    name = f"P992_Cover_{kind}_{style}"; old = bpy.data.materials.get(name)
    if old:
        return old
    mat = bpy.data.materials.new(name); mat.use_nodes = True; t = mat.node_tree; t.nodes.clear(); nt = NT(t); alb = {**_A, **LOOK[style]}
    # One number per copy, hashed from its place on the shared scatter mesh. Object Info > Random differs between laps: colours would jump at the seam.
    rnd = nt("ShaderNodeTexWhiteNoise", "Value", dict(noise_dimensions="3D"), Vector=nt("ShaderNodeTexCoord", "Generated", dict(from_instancer=True)))
    if kind == "tuft":
        g = alb["grass"]; tip = nt.attr("tip")
        c = nt.col(nt.ramp(rnd, .35, .95), tuple(q * 1.7 for q in g), (g[0] * 3.6, g[1] * 2.5, g[2] * 2.9)); c = nt.scale(c, nt.lerp(tip, .75, 1.3))
        d = nt("ShaderNodeBsdfPrincipled", None, None, Base_Color=c, Roughness=.62); d.inputs["Specular IOR Level"].default_value = .25
        tr = nt("ShaderNodeBsdfTranslucent", 0, None, Color=c); s = nt("ShaderNodeMixShader", 0, None, _0=.35, _1=d.outputs[0], _2=tr)
    else:
        a = SCANS.get(style, {}).get("rock", _L["rock"])[0]; v = nt.add(rnd, 0); p = nt("ShaderNodeTexCoord", "Object")
        p = nt("ShaderNodeVectorMath", 0, dict(operation="MULTIPLY_ADD"), _0=p, _1=(.8, .8, .8), _2=nt("ShaderNodeCombineXYZ", 0, None, _0=nt.mul(v, 9.1), _1=nt.mul(v, 5.7), _2=nt.mul(v, 3.3)))
        c = nt.v("MULTIPLY", grade(nt, image(nt, a, "d", p, True), a + "_d.jpg", (1, 1, 1)), alb["scree"]); c = nt.scale(c, nt.ramp(rnd, 0, 1, .62, 1.5))
        b = nt("ShaderNodeBump", 0, None, Strength=.5, Distance=.05, Height=image(nt, a, "h", p, True))
        s = nt("ShaderNodeBsdfPrincipled", 0, None, Base_Color=c, Roughness=.86, Normal=b)
    nt("ShaderNodeOutputMaterial", None, None, Surface=s)
    return mat
