"""Which rooms have light, measured on the shader's own text (the LAMPS block of roomfn.inc, turned into numpy): shares by hour, no pop between the near pane and the far wall, no grid.
    python3 Runtime/worldgen/tools/test_lamps.py [picture.png]"""
import os
import re
import sys

import numpy as np

R = os.path.dirname(os.path.abspath(__file__))
src = re.search(r"// LAMPS .*?// END LAMPS\n", open(os.path.join(R, "..", "godot", "shaders", "roomfn.inc")).read(), re.S).group(0)
src = re.sub(r"//.*", "", src)


class V:                                                   # vec3 and vec4 of arrays
    def __init__(self, *a):
        self.a = [q for x in a for q in (x.a if isinstance(x, V) else [np.asarray(x, float)])]

    def _o(self, o, f):
        return V(*[f(p, q) for p, q in zip(self.a, o.a if isinstance(o, V) else [o] * len(self.a))])

    __mul__ = __rmul__ = lambda s, o: s._o(o, np.multiply)
    __add__ = __radd__ = lambda s, o: s._o(o, np.add)
    __sub__ = lambda s, o: s._o(o, np.subtract)


def step_(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


G = dict(vec3=V, vec4=V, sin=np.sin, abs=np.abs, fract=lambda x: x - np.floor(x), smoothstep=step_, max=np.maximum, mix=lambda a, b, t: a + (b - a) * t)
for n, v in re.findall(r"(K\d+) = (vec3\([^)]*\))", src):
    G[n] = eval(v, G)
exec("def lamp_tri(x): " + re.search(r"float lamp_tri\(float x\) \{ (.*?); \}", src).group(1), G)
body = re.search(r"vec4 lamps\(vec3 at, bool office, float share, float blur\) \{(.*)\n\}", src, re.S).group(1)
home, office = body.split("if (office) {")[1].split("\n\t}\n")[1], body.split("if (office) {")[1].split("\n\t}\n")[0]
for name, b in (("home", home), ("office", office)):
    b = re.sub(r"\b(float|vec3|vec4) (?=\w+ =)", "", b)
    out = []
    for st in b.split(";"):
        st = " ".join(st.split())
        depth = 0
        part = ""
        for ch in st:                                      # a = 1, b = 2  ->  one statement each
            depth += (ch in "([") - (ch in ")]")
            if ch == "," and depth == 0:
                out.append(part.strip())
                part = ""
            else:
                part += ch
        out.append(part.strip())
    code = "\n\t".join(re.sub(r"\bat\.([xyz])", r"\1", s) for s in out if s)
    exec("def %s(x, y, z, share, blur):\n\t%s" % (name, code), G)


def lum(v):
    return v.a[0] * .2126 + v.a[1] * .7152 + v.a[2] * .0722


bad = 0


def check(ok, text):
    global bad
    bad += not ok
    print("ok  " if ok else "FAIL", text)


r = np.random.default_rng(992)
x, y, z = r.uniform(-6000, 6000, 300000), r.uniform(0, 60, 300000), r.uniform(-9000, 9000, 300000)
for name, dx, dy in (("home", 3.3, 2.9), ("office", 1.6, 3.7)):
    f = G[name]
    was = None
    for share in (.10, .22, .35, .42, .55, .72):
        v = f(x, y, z, share, 0.0)
        k = lum(v)
        on = k > .1
        far = lum(f(x, y, z, share, 1.0) * np.ones(len(x))).mean()
        near = lum(f(x + .05, y + .004, z + .03, share, 0.0))      # the pane lies a hand behind the wall
        swap = ((near > .1) != on).mean()
        side = np.corrcoef(on, lum(f(x + dx, y, z, share, 0.0)) > .1)[0, 1]
        up = np.corrcoef(on, lum(f(x, y + dy, z, share, 0.0)) > .1)[0, 1]
        text = "%s share %.2f: lit %.3f, light %.3f, far mean %.3f, other answer 6 cm away %.4f, like the next room %.2f, the room above %.2f" % (name, share, on.mean(), k.mean(), far, swap, side, up)
        check(abs(on.mean() - share) < .07 and .75 < k.mean() / far < 1.33 and swap < .035 and abs(up) < .2 and (abs(side) < .25 if name == "home" else side > .5), text)
        if was is not None:
            check((was & ~on).mean() < .002, "   a room that is lit at a small share is lit at a larger one: lamps go out one after another")
        was = on
v = G["home"](x, y, z, .5, 0.0)
k = lum(v)
on = k > .02
q = np.percentile(k[on], [10, 90])
warm = (v.a[0] / np.maximum(v.a[2], 1e-9))[on]
check(q[1] / q[0] > 5, "brightness of lit rooms, ninth tenth over first: %.1f times" % (q[1] / q[0]))
check((warm > 6).mean() > .6 and .02 < (warm < 1).mean() < .10, "warm %.2f, cooler %.2f, television %.2f of the lit rooms" % ((warm > 6).mean(), ((warm <= 6) & (warm >= 1)).mean(), (warm < 1).mean()))
if len(sys.argv) > 1:
    from PIL import Image
    rows = []
    for name, dx, dy in (("home", 3.3, 2.9), ("office", 1.6, 3.7)):
        for share in (.10, .22, .42, .55):
            line = []
            for h in range(6):
                X, Y = np.meshgrid(np.arange(18) * dx + h * 137.3 + 3021, np.arange(14) * dy + 4.2 + h * .37)
                v = G[name](X * np.cos(.6 * h), Y, X * np.sin(.6 * h) - h * 911., share, 0.0)
                a = np.stack([np.broadcast_to(q, X.shape) for q in v.a[:3]], -1)[::-1] / [1.55, .95, .55]
                m = np.tile(np.pad(np.ones((6, 4)), ((2, 1), (2, 1))), (14, 18))[..., None]
                line.append(np.pad(np.kron(a, np.ones((9, 7, 1))) * m + .03, ((4, 4), (4, 4), (0, 0)), constant_values=.2))
            rows.append(np.hstack(line))
    a = np.vstack(rows)
    Image.fromarray((np.clip(a * .6, 0, 1) ** (1 / 2.2) * 255).astype(np.uint8)).save(sys.argv[1])
print("lamps:", "%d failed" % bad if bad else "all good")
sys.exit(1 if bad else 0)
