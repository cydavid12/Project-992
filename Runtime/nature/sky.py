"""Test skies (Poly Haven, CC0) for captures: clamps the sun out of the panorama and stores its direction. rt/light owns the real sky."""
import json, os, urllib.request, cv2, numpy as np
O = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "cache", "nature", "built", "sky"); os.makedirs(O, exist_ok=True); J = {}
for i in ("kloofendal_48d_partly_cloudy_puresky", "kloofendal_overcast_puresky", "syferfontein_18d_clear_puresky"):
    p = f"{O}/{i}_src.hdr"
    if not os.path.exists(p): open(p, "wb").write(urllib.request.urlopen(urllib.request.Request(f"https://dl.polyhaven.org/file/ph-assets/HDRIs/hdr/2k/{i}_2k.hdr", headers={"User-Agent": "asset-fetch/1.0"}), timeout=120).read())
    a = cv2.imread(p, -1).astype(np.float32); h, w = a.shape[:2]; l = a.mean(2); b = cv2.GaussianBlur(np.minimum(l, 5e4), (0, 0), 4); y, x = np.unravel_index(b.argmax(), b.shape); el, az = (0.5 - (y + .5) / h) * np.pi, ((x + .5) / w) * 2 * np.pi
    up = l[:h // 2]; wt = np.sin((np.arange(h // 2)[:, None] + .5) / h * np.pi) * np.cos((np.arange(h // 2)[:, None] + .5) / h * np.pi); cap = np.percentile(up, 99) * 1.6; c = np.minimum(a, cap * a / np.maximum(a.max(2, keepdims=True), 1e-6)); m = float((c[:h // 2].mean(2) * wt).sum() / (wt.sum() * w)); c = c / m
    # Godot's panorama: direction x = sin(az') .. ; u = atan2(x, -z) / 2pi + .5
    u = (x + .5) / w; phi = (u - .5) * 2 * np.pi; J[i] = dict(sun=[float(np.sin(phi) * np.cos(el)), float(np.sin(el)), float(-np.cos(phi) * np.cos(el))], sun_share=float(l.max() / m)); c = cv2.resize(c, (4096, 2048), interpolation=cv2.INTER_CUBIC) if False else c; cv2.imwrite(f"{O}/{i}.hdr", np.maximum(c, 0))
json.dump(J, open(f"{O}/sky.json", "w"), indent=0); print(J)
