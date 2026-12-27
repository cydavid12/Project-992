"""Clouds without a renderer: compiles the real shaders as C++ (clang) and draws what the driver sees, or counts the work. Seconds instead of minutes, no drawing slot.
python3 cloud_desk.py out=PREFIX size=640x360 q=medium shots=name:cloud/rain[/towers[/deep=.5/size=..]]:sun_alt:sun_az:yaw:pitch,...        weather by the app's numbers or a name of weather.json
python3 cloud_desk.py count=1 shots=...                 texture reads, steps, light rays per ray over the whole map (as cloud_cost.sh, which runs in the engine)
map=1 reads the finished map as the sky does (texels, grain).  turn=DEGREES: the car has turned that far since the map was begun.  light=DIR takes another copy of p992_light, clock= seconds, set=top:3000,cover:.4 overrides. Exposure and tone curve are copies of light_rig.gd and AgX, close but not the engine: judge shapes here, prove in Godot."""
import sys, os, re, json, subprocess, tempfile, hashlib, numpy as np
from PIL import Image
here = os.path.dirname(os.path.abspath(__file__)); a = dict(out="desk", size="640x360", q="medium", light=os.path.join(here, "../p992_light"), clock="0", fov="50", eye="4", count="0", map="0", turn="0", set="", shots="broken:.5/0:41:180:270:9", wind="0,0")
a.update(x.split("=", 1) for x in sys.argv[1:]); sh = os.path.join(a["light"], "shaders"); L709 = np.array([.2126, .7152, .0722]); PI = np.pi
work = os.path.join(tempfile.gettempdir(), "p992_desk"); os.makedirs(work, exist_ok=True)

def cpp(name):
    def inc(t): return re.sub(r'#include "(.*?)"', lambda m: "" if m[1] == "atmo_common.glslinc" else inc(open(os.path.join(sh, m[1])).read()), t)
    t = inc(open(os.path.join(sh, name + ".glsl")).read())
    if name == "clouds": t += "\n" + re.search(r"float through\(.*?\n}\n", open(os.path.join(sh, "cloud_shadow.glsl")).read(), re.S)[0]
    t = re.sub(r"^(#\[compute\]|#version.*)$", "", t, flags=re.M)
    t = re.sub(r"layout\([^)]*\) in;", "", t); t = re.sub(r"layout\([^)]*\) uniform restrict writeonly image(\dD) dst;", lambda m: "static thread_local Img%s dst;" % m[1][0], t); t = re.sub(r"layout\([^)]*\) uniform sampler\dD \w+;", "", t)
    t = re.sub(r"layout\(push_constant, std430\) uniform C \{ (.*?) \} pc;", r"static struct { \1 } pc;", t)
    return fix(t, name)
def fix(t, name):
    t = re.sub(r"\bout (vec\d|float) (\w+)", r"\1 &\2", t)
    t = re.sub(r"(?<![\w.])(\d+\.\d*(?:e-?\d+)?|\d+e-?\d+|\.\d+)(?![\w.])", r"\1f", t)
    t = re.sub(r"\b(u?i?vec\d)\(", r"mk_\1(", t); t = t.replace("void main()", "static void main_()").replace("S == p.sun.xyz", "same(S, p.sun.xyz)").replace("round(", "round_(")
    if name == "clouds":
        t = re.sub(r"(float x = u\.x.*?;)", r"\1 if (G_view) { az = G_az; el = G_el; }", t, count=1); t = re.sub(r"imageStore\(dst, px, (.*)\);", r"G_out = \1;", t)
        t = re.sub(r"(i < int\(steps.*?\{)", r"\1 steps_++;", t, count=1); t = re.sub(r"(float to_light\(.*?\{)", r"\1 lights_++;", t, count=1)
    t = re.sub(r"^float (\w+ = [^;(]*;)", r"static thread_local float \1", t, flags=re.M)   # globals of a shader belong to one ray
    return "namespace %s_ {\n%s\n}\n" % (name, t) if name else t
def build():
    c = open(os.path.join(sh, "atmo_common.glslinc")).read(); c = re.sub(r"layout\(set = 0, binding = 0.*?\} p;", "", c, flags=re.S)
    g = fix(c, "") + "".join(cpp(n) for n in ["transmittance", "multiscatter", "skyview", "noise", "clouds"])
    src = open(os.path.join(here, "cloud_desk.cpp")).read(); h = hashlib.md5((g + src).encode()).hexdigest()[:12]; b = os.path.join(work, "desk_" + h)
    if not os.path.exists(b):
        d = os.path.join(work, h); os.makedirs(d, exist_ok=True); open(d + "/gen.inc", "w").write(g); open(d + "/m.cpp", "w").write(src.replace("#include <cmath>", "#include <cmath>\n#include <cstring>"))
        r = subprocess.run(["clang++", "-std=c++17", "-O3", "-ffast-math", "-fno-finite-math-only", "-march=native", "-w", "-I" + d, d + "/m.cpp", "-o", b, "-lpthread"], capture_output=True, text=True)
        if r.returncode: sys.exit(r.stderr[:4000])
    return b, os.path.join(work, "noise_" + hashlib.md5(open(os.path.join(sh, "noise.glsl"), "rb").read()).hexdigest()[:8])

ss = lambda x, a, b: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1)); mix = lambda a, b, t: a + (b - a) * t
W = json.load(open(os.path.join(a["light"], "data/weather.json"))); PL = json.load(open(os.path.join(a["light"], "data/places.json")))["miami"]
PL["glow"] = json.load(open(os.path.join(a["light"], "data/cities.json")))["miami"]["glow"]      # as the app does
def gd_from_director(d):
    """from_director() of app_rig.gd, read from the file so that the two never part."""
    s = open(os.path.join(a["light"], "app_rig.gd")).read(); b = re.search(r"static func from_director.*?\n(.*?)\n\n", s, re.S)[1]
    b = re.sub(r"\t", "", b); b = re.sub(r"^var (\w+)(: float)? :?= ", r"\1 = ", b, flags=re.M); b = re.sub(r"  +#.*|##.*", "", b); b = b.replace("return {", "R = {"); b = re.sub(r"^if (.*?): (.*)$", lambda m: "if %s: %s" % (m[1], m[2]), b, flags=re.M)
    b = re.sub(r"(\S+) if (.*?) else (\S+?),", r"\1 if \2 else \3,", b).replace("d.visibility_m", "d['visibility_m']")
    D = type("D", (dict,), dict(has=lambda q, n: n in q, __getattr__=lambda q, n: q[n])); k = dict(d=D(d), maxf=max, minf=min, lerpf=mix, clampf=lambda x, p, q: min(max(x, p), q), smoothstep=lambda p, q, x: float(ss(x, p, q)), pow=pow, float=float); exec(b, k); return k["R"]
RAY = np.array([7.326e-6, 14.262e-6, 33.1e-6]); OZ = np.array([2.567e-6, 1.716e-6, .085e-6]); SUNC = np.array([1.1084, .9762, .9174]); RG, RT = 6360e3, 6460e3
LUX = [[20, 3.74, 3.97, -4.07, 1.47], [5, 3.05, 13.28, -45.98, 64.33], [-.8, 2.88, 22.26, -207.64, 1034.30], [-5, 2.88, 21.81, -258.11, -858.36], [-12, 2.70, 12.17, -431.69, -1899.83], [-18, 13.84, 262.72, 1447.42, 2797.93]]
def lux(al):
    for r in LUX:
        if al >= r[0]: x = al / 90; return 10 ** (r[1] + r[2] * x + r[3] * x * x + r[4] * x ** 3)
    return 0.
def hour(al):
    """HOUR of light_rig.gd: stops, depth and colour of the sky seen, its light on things."""
    m = re.search(r"const HOUR := (.*)", open(os.path.join(a["light"], "light_rig.gd")).read()); T = json.loads(m[1]) if m else [[-90, [0, 1, 1, 1]], [90, [0, 1, 1, 1]]]
    for p, q in zip(T, T[1:]):
        if al <= q[0]: return [mix(x, y, float(ss(al, p[0], q[0]))) for x, y in zip(p[1], q[1])]
def band(al, az, yaw, pit, w0, h0):
    """show.w of sky.gdshader: the red band."""
    f = np.tan(np.radians(float(a["fov"])) / 2); y, x = np.mgrid[0:h0, 0:w0]; u = ((x + .5) / w0 * 2 - 1) * f * w0 / h0; v = (1 - (y + .5) / h0 * 2) * f; p = np.radians(pit); d = np.stack([u, v * np.cos(p) + np.sin(p), np.cos(p) - v * np.sin(p)], -1); d /= np.linalg.norm(d, axis=-1, keepdims=True)
    da = np.radians(yaw - az) + np.arctan2(d[..., 0], d[..., 2]); da -= 2 * PI * np.floor(da / 2 / PI + .5); k = (1 - float(ss(al, -3.5, .5))) * float(ss(al, -11, -6)) * np.exp(-np.maximum(np.arcsin(d[..., 1]), 0) * 8 - da * da * .7); return 1 + (np.array([1.3, .75, .52]) - 1) * k[..., None]
def job(w, al, az):
    """The uniform block of light_rig.gd _update() and its exposure."""
    vis = min(PL["vis"][11] * (1 + 1.2 * w["direct"] * (1 - w["rain"]) * w.get("dry", 1.)), w["vis_km"]) * 1000; v = max(11000., 1.6 * vis if vis < 20000 else vis); ext = max(3.912 / v - 13.558e-6, 3e-6)
    msca = mix(np.array([.97, 1, 1.04]), np.array([1, .86, .62]), w["dust"]) * ext * .93; mh = mix(750, 1300, ss(v, 18000, 32000)); g = mix(.70, .76, ss(v, 18000, 24000)); fog = max(0, 3.912 / vis - ext - 13.558e-6); fh = w.get("fog_h", 500.)
    sd = np.array([np.cos(np.radians(al)) * np.sin(np.radians(az)), np.sin(np.radians(al)), -np.cos(np.radians(al)) * np.cos(np.radians(az))]); md = np.array([.4, .8, .45]); md /= np.linalg.norm(md)
    r = RG + 4; mu = sd[1]; D = -r * mu + np.sqrt(max(0, r * r * (mu * mu - 1) + RT * RT)); od = 0
    for i in range(40): m = (i + .5) / 40; s = m * m * D; y = max(np.sqrt(r * r + s * s + 2 * r * mu * s) - RG, 0); od = od + (RAY * np.exp(-y / 8000) + ext * np.exp(-y / mh) + fog * np.exp(-y / fh) + OZ * max(0, 1 - abs(y - 25000) / 15000)) * (2 * i + 1) / 1600 * D
    ts = SUNC * np.exp(-od) * ss(mu + np.sqrt(max(0, 1 - RG * RG / r / r)), -.0046, .0046); closed = w["cover"] * w["layered"]; clear = lux(al) / 1000
    tone = ts * max(mu, 0) * 128 + np.array([.55, .85, 1.35]) * max(clear, 1e-8) * .25; tone /= tone @ L709; tone = mix(tone, np.array([.97, 1, 1.05]), .8 * ss(al, -4, 6) * closed); deck = tone * clear * w["trans"] * closed / PI; under = mix(1, w["direct"], ss(w["cover"], .3, 1))
    moon = .00096 if al < -6 else 0.; city = 0.; crgb = np.array([1e-6, .74e-6, .5e-6])
    for q in PL["glow"]: k = q[2] * (1 + 2.6 * w["cover"]) * ss(-al, -1, 5) * .022; city += k * 2; crgb = crgb + k * np.array(q[3])
    m = {"test": (576, 448, 28), "low": (1152, 896, 32), "medium": (1728, 1344, 40), "high": (2304, 1792, 48), "photo": (3456, 2688, 72)}[a["q"]]; gr = PL["albedo"]; eye = float(a["eye"]); clk = float(a["clock"]); wx, wz = map(float, a["wind"].split(","))
    P = [*sd, 128. if al > -18.5 else 0, *md, moon, 0, eye, 0, np.radians(270), *msca, mh, ext, g, fog, fh, *deck, under, w["base"], w["top"], w["cover"], w["ext"], w["scale"], w["layered"], wx, wz, w["ci_cover"], w["ci_od"], w["ci_scale"], 9000, wx, wz, city * .25, crgb[1] / crgb[0], 0, 1, np.radians(float(yaw) + float(a['turn'])) if 'yaw' in globals() else 0, 0, m[0], m[1], m[2], 8000, *gr, crgb[2] / crgb[0], 0, eye, 0, clk, wx, wz, wx, wz]; P[43] = w.get('heap', 1.)
    es = ts * 128; lum = clear * mix(1, w["trans"], closed); st = mix(np.array([.94, 1, 1.22]), tone, closed); sky = st / (st @ L709) * max(lum - es @ L709 * max(mu, 0) * (1 - closed), .12 * lum) + city * 2; shade = .75 * (1 - ss(closed, .75, 1) * (1 - w["direct"])); sun = es * shade
    lev = (sky @ L709 + sun @ L709 * max(mu, 0)) * 1000; e = np.log2(max(lev + .3 * (sun @ L709) * 1000 * (1 - max(mu, 0)), 1e-6) / 2.5); e += .1 * max(0, 12 - e); ne = PL["night_ev"]; e = np.log2(2 ** max(e, ne - 8) + 2 ** ne)
    e += mix(.2, .55, w["direct"]) * ss(al, -7, -2) * (1 - ss(al, 3, 10)); e -= 1.0 * ss(al, -6, 8) * (1 - .9 * closed); e -= .85 * (1 - ss(al, -8, 0)); H = hour(al); e -= H[0] * (1 - .5 * closed); k = .75 * ss(al, 2, 25) + (.12 if H[1] < 1 or H[3] > 1 else .32) * (1 - ss(al, 2, 25)); tot = sky + sun * max(mu, .15); tot = tot / (tot @ L709); bal = tot ** -k; bal[1] *= 1 - .03 * ss(-al, -20, -5) * ss(al, -8, -2); bal /= bal @ (L709 * tot)
    if al < -5: bal = mix(np.array([.65, 1.02, 1.84]), np.array([.96, 1., 1.09]), float(ss(al, -10, -4)))     # white_gains(3900 K) once the lamps rule
    G = city * crgb / crgb.max() * .5; NB = [float(x) for x in re.search(r'night_blue = vec4\((.*?)\)', open(os.path.join(a['light'], 'sky.gdshader')).read())[1].split(',')]
    return P, 1000 / (1.2 * 2 ** e), bal, es, [*sky, *G, *NB]
AI = np.array([[.856627153315983, .0951212405381588, .0482516061458583], [.137318972929847, .761241990602591, .101439036467562], [.11189821299995, .0767994186031903, .811302368396859]]); T20 = np.array([[.6274, .3293, .0433], [.0691, .9195, .0113], [.0164, .0880, .8956]])
def agx(c, k=1.5, white=6.):
    """The engine's AgX (Allen's curve in the inset space) with the contrast and white point of grade()."""
    x = np.maximum(c @ T20.T @ AI.T, 0); m = .18; toe = (1 / m - 1) * m ** k; sl = k * m ** (k - 1) * toe / (m ** k + toe) ** 2; w = (white - m) ** 2 / (1 - m) * sl; t = np.maximum(x - m, 0)
    y = np.where(x < m, x ** k / (x ** k + toe), sl * t * (1 + t / w) / (1 + sl * t / (1 - m)) + m)
    ao = np.array([[1.1271005818144368, -.11060664309660323, -.016493938717834573], [-.1413297634984383, 1.157823702216272, -.016493938717834257], [-.14132976349843826, -.11060664309660294, 1.2519364065950405]])
    v = np.clip(np.clip(y, 0, 1) @ ao.T @ np.linalg.inv(T20).T, 0, 1); return np.where(v < .0031308, 12.92 * v, 1.055 * np.maximum(v, 1e-9) ** (1 / 2.4) - .055)
def weather(s):
    if "/" in s: q = [float(x) for x in s.split("/")[:3]]; w = gd_from_director(dict(cloud=q[0], rain=q[1], towers=q[2] if len(q) > 2 else 0., humidity=.45, **{k: float(v) for k, v in (x.split('=') for x in s.split('/')[3:])}))
    else: w = dict(W["weather"][W["alias"].get(s, s)])
    for x in filter(None, a["set"].split(",")): w[x.split(":")[0]] = float(x.split(":")[1])
    return w
def sheet():
    n = [s.split(":")[0] for s in filter(None, a["shots"].split(","))]; I = [Image.open("%s_%s.png" % (a["out"], x)) for x in n]; cols = int(a["sheet"]); w, h = I[0].size; o = Image.new("RGB", (cols * w, -(-len(I) // cols) * h))
    for i, im in enumerate(I): o.paste(im, (i % cols * w, i // cols * h))
    o.save(a["out"] + ".png")
if __name__ == "__main__":
    b, noise = build(); w0, h0 = map(int, a["size"].split("x"))
    for s in filter(None, a["shots"].split(",")):
        n, we, al, az, yaw, pit = s.split(":"); P, k, bal, es, sky = job(weather(we), float(al), float(az)); cnt = a["count"] == "1"
        if cnt: w0, h0 = 216, 168
        f = os.path.join(work, "j%d" % os.getpid()); np.array(P + [w0, h0, np.radians(float(yaw)), np.radians(float(pit)), np.radians(float(a["fov"])), 1 if cnt else 2 * int(a['map']), 0, *es, *sky], np.float32).tofile(f)
        r = subprocess.run([b, f, f + "o", noise], capture_output=True, text=True); assert r.returncode == 0, (r.returncode, r.stderr[:500]); R = np.fromfile(f + "o", np.float32).reshape(h0, w0, 4); bad = int((~np.isfinite(R)).sum())
        print("DESK", n, "reads, steps, light rays per ray:", r.stdout.strip(), "NOT NUMBERS %d" % bad if bad else "", "clear sky share %.2f" % (R[..., 3] > .5).mean() if cnt else "", flush=True)
        if not cnt: al = float(al); H = hour(al); c = np.maximum(R[..., :3], 0); c = c * band(al, float(az), float(yaw), float(pit), w0, h0) if H[1] < 1 or H[3] > 1 else c; Y = (c @ L709)[..., None]; c = np.maximum(Y + (c - Y) * H[2], 0); ro = float(ss(al, -8, -3) * (1 - ss(al, 5, 14))) if H[1] < 1 else 0.; c = c * np.array([1 + .07 * ro, 1 - .11 * ro, 1 + .06 * ro]) * H[1] * (1 + (np.array([1.04, .89, 1.30]) - 1) * (1 - float(ss(al, -10, -4))) * (H[1] < 1 or H[3] > 1)); m = c.max(-1, keepdims=True) * k; c = c / (1 + m * .35 * ro * (1 - ss(m, 40, 400))) * k * bal; Y = (c @ L709)[..., None]; c = np.maximum(Y + (c - Y) * 1.2, 0); Image.fromarray((agx(c, mix(1.25, mix(1.42, 1.5, ss(float(al), 6, 30)), ss(float(al), -6, 2)), mix(16.29, 6, ss(float(al), -5, 1))) * 255 + .5).astype(np.uint8)).save("%s_%s.png" % (a["out"], n))
        os.remove(f); os.remove(f + "o")
    if "sheet" in a: sheet()
