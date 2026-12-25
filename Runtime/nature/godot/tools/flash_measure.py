"""Per plant, the largest frame-to-frame jump in cover (m2) and colour. Reads a flash.gd frame directory."""
import json, os, sys
import cv2
import numpy as np

SKY = np.array([0.22, 0.58, 0.96], np.float32)
# Ground albedo is purple so a leaf (green) and a trunk (red, little blue) stay apart from it, shadows included.
def chroma_g(rgb):
    return rgb[..., 1] / (rgb.sum(-1) + 1e-4)

def load(path):
    bgr = cv2.imread(path, cv2.IMREAD_COLOR)
    if bgr is None: raise SystemExit("missing " + path)
    return bgr[..., ::-1].astype(np.float32) / 255.

def cam(z, eye_y, look_y):
    eye = np.array([0., eye_y, z], np.float32)
    at = np.array([0., look_y, z - 10.], np.float32)
    zax = eye - at; zax /= np.linalg.norm(zax)
    xax = np.cross(np.array([0., 1., 0.]), zax); xax /= np.linalg.norm(xax)
    yax = np.cross(zax, xax)
    return eye, xax, yax, zax

def project(p, eye, xax, yax, zax, W, H, fov):
    rel = p - eye
    cx, cy, cz = np.dot(rel, xax), np.dot(rel, yax), np.dot(rel, zax)
    if cz >= -0.3: return None
    d = float(-cz); pm = (W * .5) / np.tan(np.deg2rad(fov * .5)) / d
    return W * .5 + cx * pm, H * .5 - cy * pm, d, pm

def plants():
    out = []
    z = -16.
    while z >= -400. - 1e-3:
        out.append(("palm", 9., 0., z, 12.2))
        out.append(("oak", -9., 0., z - 12., 10.5))
        z -= 24.
    return out

def box_px(im, x0, y0, x1, y1):
    H, W = im.shape[:2]
    x0, x1 = int(max(0, np.floor(x0))), int(min(W, np.ceil(x1)))
    y0, y1 = int(max(0, np.floor(y0))), int(min(H, np.ceil(y1)))
    if x1 - x0 < 2 or y1 - y0 < 2: return None
    return im[y0:y1, x0:x1]

def measure_frame(im, eye, xax, yax, zax, W, H, fov, plist):
    rows = []
    for sp, x, y, z, h in plist:
        base = np.array([x, y, z], np.float32)
        dist = float(np.linalg.norm(base - eye))
        crown = project(np.array([x, h * .55, z], np.float32), eye, xax, yax, zax, W, H, fov)
        if crown is None: rows.append(None); continue
        sx, sy, d, pm = crown
        half_w, half_h = 3.4 * pm, h * .42 * pm
        inside = 2 < sx - half_w and sx + half_w < W - 2 and 2 < sy - half_h and sy + half_h < H - 2
        crop = box_px(im, sx - half_w, sy - half_h, sx + half_w, sy + half_h)
        cover, col = None, None
        if crop is not None and inside:
            sky = np.max(np.abs(crop - SKY), -1) < .08
            plant = (~sky) & (chroma_g(crop) > .34)
            n = int(plant.sum())
            cover = n / pm / pm
            if n >= 12: col = crop[plant].mean(0)
        gpx = []
        for dx in (-4., 4.):
            for dz in (-4., 4.):
                q = project(np.array([x + dx, .05, z + dz], np.float32), eye, xax, yax, zax, W, H, fov)
                if q: gpx.append(q[:2])
        shade = None
        if len(gpx) == 4:
            xs, ys = [p[0] for p in gpx], [p[1] for p in gpx]
            gc = box_px(im, min(xs), min(ys), max(xs), max(ys))
            if gc is not None:
                sky = np.max(np.abs(gc - SKY), -1) < .08
                ground = (~sky) & (chroma_g(gc) < .30)
                if int(ground.sum()) >= 8: shade = float(gc[ground].sum(-1).mean() / 3.)
        rows.append({"d": dist, "cover": cover, "col": None if col is None else col.tolist(), "shade": shade, "in": inside})
    return rows

def jumps(series, lo, hi, key):
    best, at = 0., None
    for a, b in zip(series, series[1:]):
        if a is None or b is None: continue
        if not (lo <= a["d"] <= hi and lo <= b["d"] <= hi): continue
        if key == "col":
            if a["col"] is None or b["col"] is None: continue
            dv = float(np.linalg.norm(np.array(a["col"]) - np.array(b["col"])))
        else:
            if a[key] is None or b[key] is None: continue
            dv = abs(a[key] - b[key])
        if dv > best: best, at = dv, (a["d"], b["d"])
    return best, at

def draw(path, panels, title):
    H, W = 720, 1280
    im = np.full((H, W, 3), 244, np.uint8)
    cv2.putText(im, title, (24, 36), cv2.FONT_HERSHEY_SIMPLEX, .7, (20, 20, 20), 2, cv2.LINE_AA)
    pw = (W - 48) // 2
    for i, (name, xs, cover, colour) in enumerate(panels):
        x0, y0, y1 = 16 + i * (pw + 16), 70, H - 28
        cv2.rectangle(im, (x0, y0), (x0 + pw, y1), (210, 210, 210), 1)
        cv2.putText(im, name, (x0 + 8, y0 + 22), cv2.FONT_HERSHEY_SIMPLEX, .55, (20, 20, 20), 1, cv2.LINE_AA)
        def line(vals, color, scale):
            if not vals: return
            m = max(scale, max(vals), 1e-6)
            pts = []
            for k, v in enumerate(vals):
                px = x0 + 8 + int(k / max(1, len(vals) - 1) * (pw - 16))
                py = y1 - 8 - int(min(v / m, 1.) * (y1 - y0 - 40))
                pts.append((px, py))
            cv2.polylines(im, [np.array(pts, np.int32)], False, color, 1, cv2.LINE_AA)
            return m
        mc = line(cover, (30, 90, 180), 1.)
        mk = line([c * (mc or 1.) for c in colour], (40, 140, 50), mc or 1.)
        cv2.putText(im, "cover m2/frame  peak %.2f" % (max(cover) if cover else 0), (x0 + 8, y0 + 44), cv2.FONT_HERSHEY_SIMPLEX, .42, (30, 90, 180), 1, cv2.LINE_AA)
        cv2.putText(im, "colour x%.0f  peak %.3f" % ((mc or 1.), max(colour) if colour else 0), (x0 + 8, y0 + 62), cv2.FONT_HERSHEY_SIMPLEX, .42, (40, 140, 50), 1, cv2.LINE_AA)
    cv2.imwrite(path, im, [int(cv2.IMWRITE_JPEG_QUALITY), 86])

def main():
    src, curve, stats_path = sys.argv[1], sys.argv[2], sys.argv[3]
    man = json.load(open(os.path.join(src, "manifest.json")))
    W, H, fov = man["w"], man["h"], man["fov"]
    plist = plants()
    stats = {"plants": len(plist)}
    panels = []
    for sp in man["speeds"]:
        v = int(sp["v"]); series = [[] for _ in plist]
        curves_c, curves_k = [], []
        prev = None
        for i in range(sp["frames"]):
            im = load(os.path.join(src, "%d_%04d.png" % (v, i)))
            z = sp["z0"] - sp["step"] * i
            eye, xax, yax, zax = cam(z, man["eye_y"], man["look_y"])
            rows = measure_frame(im, eye, xax, yax, zax, W, H, fov, plist)
            for k, row in enumerate(rows):
                series[k].append(row)
            if prev:
                dc = max((abs(a["cover"] - b["cover"]) for a, b in zip(prev, rows) if a and b and a["cover"] is not None and b["cover"] is not None and 8 <= a["d"] <= 140 and 8 <= b["d"] <= 140), default=0.)
                dk = max((float(np.linalg.norm(np.array(a["col"]) - np.array(b["col"]))) for a, b in zip(prev, rows) if a and b and a["col"] is not None and b["col"] is not None and 8 <= a["d"] <= 140 and 8 <= b["d"] <= 140), default=0.)
                curves_c.append(dc); curves_k.append(dk)
            prev = rows
            if i % 80 == 0: print("measure", v, i, flush=True)
        band = {}
        for name, lo, hi, key in (("near_cover", 8, 140, "cover"), ("near_colour", 8, 140, "col"), ("shadow", 8, 80, "shade"), ("far_cover", 140, 420, "cover")):
            best, at, who = 0., None, ""
            for pi, s in enumerate(series):
                dv, where = jumps(s, lo, hi, key)
                if dv > best: best, at, who = dv, where, plist[pi][0] + "@%.0f" % plist[pi][3]
            band[name] = {"max": round(best, 3), "at_m": None if not at else [round(at[0], 1), round(at[1], 1)], "plant": who}
        stats[str(v)] = band
        panels.append(("%d m/s" % v, list(range(len(curves_c))), curves_c, curves_k))
        print(v, json.dumps(band))
    json.dump(stats, open(stats_path, "w"), indent=1)
    draw(curve, panels, "largest sudden change per frame, plants 8-140 m")
    print("wrote", curve)

if __name__ == "__main__": main()
