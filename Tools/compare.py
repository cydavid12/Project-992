"""Compare the built car with a reference photo from the solved camera (owner: w07).

Usage (from the project root):
    Tools/bl light Tools/compare.py -- KEY [--parts body,aero] [--width 960] [--samples 24] [--clay] [--crop x0,y0,x1,y1]
                                    [--alt] [--quality draft|final] [--out DIR]
KEY     direct_side, direct_back, direkte_front, 3-4tel_Heck, 3-4_front_low, 4_front_high, _BKOS0298, _F1A4489
        (aliases side, back, front, r34, f34, high).
--parts comma list of Vehicle modules; default is every part that builds. Failures are printed, not hidden.
--clay  neutral grey override, best for judging shape. --alt uses the w01 camera solve instead of the joint solve.
--crop  photo pixels (full resolution); --width is then the width of the crop, so small details can be checked sharply.
Output (default <scratch>/compare/KEY[_clay]/, outside the repo because the photos must never be committed):
    render.png  side.png (photo | render)  overlay.png (50/50)  outline.png  report.json
outline.png: photo with the render silhouette in red, the photo silhouette in cyan. Areas only in the render are
tinted red, areas only in the photo cyan. The photo silhouette is a GrabCut segmentation seeded by the render, so it
is weak where the car meets its shadow: rows below hub height are excluded from the report. With a partial part list or
a crop only the render outline is meaningful and no numbers are reported.
"""
import argparse, glob, json, os, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
SCRATCH = os.environ.get("P992_SCRATCH", "/tmp/claude-0/s/265871169606/scratchpad")
ALL = ["body", "aero", "lights", "details", "wheels", "interior"]


def composite(job):
    """Runs in system python (PIL, cv2, numpy)."""
    import cv2, numpy as np
    j = json.load(open(job))
    out = j["out"]
    r = cv2.imread(out + "/render.png", cv2.IMREAD_UNCHANGED)
    r = (r / (257 if r.dtype == np.uint16 else 1)).astype(np.float32)
    ph = cv2.imread(j["photo"])
    if j["crop"]:
        x0, y0, x1, y1 = j["crop"]
        ph = ph[y0:y1, x0:x1]
    h, w = r.shape[:2]
    ph = cv2.resize(ph, (w, h), interpolation=cv2.INTER_AREA)
    a = r[..., 3:] / 255
    rgb = r[..., :3]                                   # PNG alpha is straight
    comp = rgb * a + 150 * (1 - a)
    cv2.imwrite(out + "/side.png", np.hstack([ph, comp.astype(np.uint8)]))
    cv2.imwrite(out + "/overlay.png", (ph * (1 - a / 2) + rgb * a / 2).astype(np.uint8))
    m = (a[..., 0] > 0.5).astype(np.uint8)
    lines = lambda k: cv2.findContours(k, cv2.RETR_LIST, cv2.CHAIN_APPROX_NONE)[0]
    img, rep = ph.copy(), {"key": j["key"], "parts": j["parts"], "errors": j["errors"], "seconds": j["seconds"]}
    if j["full"] and m.any():
        k = max(5, w // 60) | 1
        se = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k))
        g = np.full((h, w), cv2.GC_BGD, np.uint8)
        g[cv2.dilate(m, se) > 0] = cv2.GC_PR_BGD
        g[m > 0] = cv2.GC_PR_FGD
        g[cv2.erode(m, se) > 0] = cv2.GC_FGD
        cv2.grabCut(ph, g, None, np.zeros((1, 65)), np.zeros((1, 65)), 6, cv2.GC_INIT_WITH_MASK)
        p = ((g == 1) | (g == 3)).astype(np.uint8)
        p = cv2.morphologyEx(p, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
        for mask, col in ((m & (1 - p), (60, 60, 255)), (p & (1 - m), (255, 255, 0))):
            img[mask > 0] = (0.5 * img[mask > 0] + 0.5 * np.array(col)).astype(np.uint8)
        big = lambda k: [c for c in lines(k) if cv2.contourArea(c) > w * h * 2e-4]
        cv2.drawContours(img, big(p), -1, (255, 255, 0), 1, cv2.LINE_AA)
        edge = np.ones((h, w), np.uint8)
        cv2.drawContours(edge, big(p), -1, 0, 1)
        dist = cv2.distanceTransform(edge, cv2.DIST_L2, 5)
        pts = np.vstack(big(m))[:, 0]
        pts = pts[pts[:, 1] < j["hub_row"]]
        d = dist[pts[:, 1], pts[:, 0]]
        mm = d * j["mm_per_px"]
        worst = pts[np.argmax(d)]
        rep["outline_mm"] = {"median": round(float(np.median(mm)), 1), "p90": round(float(np.percentile(mm, 90)), 1),
                             "max": round(float(mm.max()), 1), "worst_at_photo_px": (worst * j["photo_scale"]).round().tolist(),
                             "note": f"above hub height; search band about {k * j['mm_per_px'] / 2:.0f} mm, so larger errors saturate"}
    cv2.drawContours(img, lines(m), -1, (60, 60, 255), 1, cv2.LINE_AA)
    cv2.imwrite(out + "/outline.png", img)
    json.dump(rep, open(out + "/report.json", "w"), indent=1)
    print(json.dumps(rep))


def main():
    import time
    import bpy
    sys.path[:0] = [HERE, os.path.join(HERE, "..", "Vehicle")]
    import common, studio
    from mathutils import Vector
    ap = argparse.ArgumentParser(prog="compare.py")
    ap.add_argument("key")
    ap.add_argument("--parts", default=",".join(ALL))
    ap.add_argument("--width", type=int, default=960)
    ap.add_argument("--samples", type=int, default=24)
    ap.add_argument("--crop")
    ap.add_argument("--out")
    ap.add_argument("--quality", default="draft")
    ap.add_argument("--clay", action="store_true")
    ap.add_argument("--alt", action="store_true")
    a = ap.parse_args(sys.argv[sys.argv.index("--") + 1:])
    key, solve = studio.solved(a.key)
    photo = glob.glob(f"{SCRATCH}/ref/hi/{key}*")
    if not photo:
        raise SystemExit(f"reference photo {key} is missing from {SCRATCH}/ref/hi")
    out = a.out or f"{SCRATCH}/compare/{key.strip('_')}{'_clay' if a.clay else ''}"
    os.makedirs(out, exist_ok=True)
    t0 = time.time()
    common.clear_scene()
    parts = [p for p in a.parts.split(",") if p]
    _, built, errors = common.build_car(a.quality, parts)
    for k, v in errors.items():
        print("BUILD FAILED", k, v[:200])
    if not built:
        raise SystemExit("no part built; nothing to compare")
    cam = studio.photo_camera(key, a.width, a.alt)
    studio.setup("studio", cam, samples=a.samples, threshold=0.03, transparent=True)
    for n in ("Studio_Cove",):                         # keep its reflections and bounce, drop it from the picture
        bpy.data.objects[n].visible_camera = False
    sc = bpy.context.scene
    (w, h), crop = solve["size"], None
    if a.crop:
        crop = x0, y0, x1, y1 = [int(v) for v in a.crop.split(",")]
        s = a.width / (x1 - x0)
        c = cam.data
        # crop by moving the principal point and scaling the focal length
        c.shift_x = (c.shift_x * w + (x0 + x1 - w) / 2) / (x1 - x0)
        c.shift_y = (c.shift_y * w - (y0 + y1 - h) / 2) / (x1 - x0)
        c.lens *= w / (x1 - x0)
        sc.render.resolution_x, sc.render.resolution_y = a.width, round((y1 - y0) * s)
    if a.clay:
        m = bpy.data.materials.new("Clay")
        m.use_nodes = True
        b = m.node_tree.nodes["Principled BSDF"]
        b.inputs["Base Color"].default_value, b.inputs["Roughness"].default_value = (0.35, 0.35, 0.35, 1), 0.32
        bpy.context.view_layer.material_override = m
    sc.render.filepath = out + "/render.png"
    bpy.ops.render.render(write_still=True)
    cv = cam.matrix_world.inverted() @ Vector((0, 1.22, 0.36))
    f_px = cam.data.lens / 36 * a.width
    job = dict(out=out, photo=photo[0], crop=crop, key=key, parts=list(built), errors={k: v[:200] for k, v in errors.items()}, seconds=round(time.time() - t0, 1),
               full=not crop and set(built) >= {"body", "aero", "wheels"}, mm_per_px=1000 * -cv.z / f_px,
               hub_row=(sc.render.resolution_y / 2 + cam.data.shift_y * a.width + f_px * cv.y / cv.z), photo_scale=w / a.width)
    json.dump(job, open(out + "/job.json", "w"))
    env = {k: v for k, v in os.environ.items() if not k.startswith("PYTHON")}
    subprocess.run(["python3", os.path.abspath(__file__), "--composite", out + "/job.json"], check=True, env=env)
    print("compare output:", out)


if __name__ == "__main__":
    if "--composite" in sys.argv:
        composite(sys.argv[-1])
    else:
        main()
