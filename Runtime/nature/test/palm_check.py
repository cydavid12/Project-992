"""Do the levels of a palm agree?  python3 Runtime/nature/test/palm_check.py [palm ...] [--picture out.png]
For every palm, variant and level: triangles, draws, and the area of the crown's outline seen from two sides against level 0 (2.5 cm pixels; a gap of more than 12 % would show as a jump). Ends with 1 when a limit is broken."""
import os, sys
import numpy as np, cv2
H = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [H + "/..", H + "/../../../World"]
import palms
BUDGET = {"palm_coconut": (28000, 10500, 2300), "palm_royal": (22000, 7000, 1500), "palm_date": (28000, 9500, 2600), "palm_sabal": (13000, 6000, 1500)}
def tris(m):
    A = m.arrays(); st = np.r_[0, np.cumsum(A["sizes"])[:-1]]; q = A["sizes"] == 4; L = A["loops"]; return A["v"], np.concatenate([np.stack([L[st], L[st + 1], L[st + 2]], 1), np.stack([L[st[q]], L[st[q] + 2], L[st[q] + 3]], 1)]), len(A["slots"])
def outline(v, t, az, px=.025):
    x = v[:, 0] * np.cos(az) + v[:, 1] * np.sin(az); q = np.stack([(x + 7) / px, (v[:, 2].max() + 1 - v[:, 2]) / px], 1); im = np.zeros((int((v[:, 2].max() + 1.5) / px), int(14 / px)), np.uint8)
    for p in np.round(q[t] * 16).astype(np.int32): cv2.fillConvexPoly(im, p, 255, cv2.LINE_8, 4)
    return im
if __name__ == "__main__":
    a = sys.argv[1:]; pic = a.pop(a.index("--picture") + 1) if "--picture" in a else None; names = [q for q in a if q[0] != "-"] or list(palms.S); bad = 0; rows = []
    for n in names:
        for var in range(4):
            line, ref = [], None
            for lod in range(4):
                v, t, d = tris(palms.palm(n, var, lod)); assert np.isfinite(v).all(), (n, var, lod); O = [outline(v, t, z) for z in (.3, 1.9)]; s = np.mean([(o > 0)[:int((v[:, 2].max() + 1 - palms.S[n]["H"][var] * .8) / .025)].sum() for o in O]) * 6.25e-4; ref = ref or s; line.append(f"{len(t):6d} tri {d} draws {s / ref:5.2f}"); over = lod < 3 and len(t) > BUDGET[n][lod]; off = abs(s / ref - 1) > (.12 if lod < 3 else .3); bad += int(over) + int(off); line[-1] += (" BUDGET" if over else "") + (" AREA" if off else "")
                if pic and lod < 3: rows.append(O[0])
            print(f"{n} {var}: " + " | ".join(line) + f" | crown {ref:.1f} m2", flush=True)
    if pic: h = max(r.shape[0] for r in rows); w = np.hstack([255 - np.vstack([np.zeros((h - r.shape[0], r.shape[1]), np.uint8), r]) for r in rows]); cv2.imwrite(pic, cv2.resize(w, None, fx=.4, fy=.4, interpolation=cv2.INTER_AREA))
    print("palms:", "FAILED %d" % bad if bad else "ok"); sys.exit(bool(bad))
