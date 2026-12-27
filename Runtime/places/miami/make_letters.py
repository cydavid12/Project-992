"""Outlines of the letters over the shops of the Design District, cut into triangles: letters.json, read by design.py.  python3 Runtime/places/miami/make_letters.py   (needs fonttools and cache/stores/font; only when names or fonts change)
Fonts: Josefin Sans and DM Serif Display, SIL Open Font License 1.1 (Runtime/ASSETS.csv)."""
import json
import os
import sys

import numpy as np
from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer
from shapely.geometry import Polygon

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "..", "..", "worldgen")]
import design                                                              # noqa: E402
import wg_common as C                                                      # noqa: E402
from wg_buildings import ear, polys                                        # noqa: E402


def glyph(gs, name, cap):
    g = gs[name]
    pen = DecomposingRecordingPen(gs)
    g.draw(pen)
    rings, cur = [], []
    for op, a in pen.value:
        if op == "moveTo":
            cur = [a[0]]
        elif op == "lineTo":
            cur.append(a[0])
        elif op == "qCurveTo":
            p = list(a)
            on = cur[-1]
            for i in range(len(p) - 1):
                c = p[i]
                e = p[i + 1] if i == len(p) - 2 else ((p[i][0] + p[i + 1][0]) / 2, (p[i][1] + p[i + 1][1]) / 2)
                cur += [((1 - s) ** 2 * on[0] + 2 * s * (1 - s) * c[0] + s * s * e[0], (1 - s) ** 2 * on[1] + 2 * s * (1 - s) * c[1] + s * s * e[1]) for s in (.5, 1)]
                on = e
        elif op == "curveTo":
            o, b, c, e = cur[-1], *a
            cur += [tuple((1 - s) ** 3 * o[i] + 3 * s * (1 - s) ** 2 * b[i] + 3 * s * s * (1 - s) * c[i] + s ** 3 * e[i] for i in (0, 1)) for s in (.34, .67, 1)]
        elif op in ("closePath", "endPath") and len(cur) > 2:
            rings.append(cur)
            cur = []
    g_ = Polygon()
    for q in rings:                                                # inner outlines cut holes, whatever way round they run
        g_ = g_.symmetric_difference(Polygon(q).buffer(0))
    V, F, n = [], [], 0
    for p in polys(g_):
        v, f = ear(p.simplify(cap * .004))
        V.append(v)
        F.append(f + n)
        n += len(v)
    return dict(v=(np.concatenate(V) / cap).round(4).ravel().tolist() if V else [], f=np.concatenate(F).ravel().tolist() if F else [], w=round(g.width / cap, 4))


out, use = {}, sorted(set("".join(design.NAMES) + "PARKINGVALET") - {" "})
for font in dict.fromkeys(design.FONTS):
    t = TTFont(os.path.join(C.ROOT, "cache", "stores", "font", font))
    if "fvar" in t:
        x = t["fvar"].axes[0]
        t = instancer.instantiateVariableFont(t, {"wght": min(max(330, x.minValue), x.maxValue)})
    gs, cm, cap = t.getGlyphSet(), t.getBestCmap(), getattr(t["OS/2"], "sCapHeight", 0) or 700
    out[font] = {c: glyph(gs, cm[ord(c)], cap) for c in use}
json.dump(out, open(os.path.join(HERE, "letters.json"), "w"), separators=(",", ":"))
print({k: (len(v), sum(len(q["f"]) // 3 for q in v.values())) for k, v in out.items()}, os.path.getsize(os.path.join(HERE, "letters.json")), "bytes")
