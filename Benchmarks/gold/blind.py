"""Blind sheet: crops of the gold frame mixed with crops of real photographs taken through the same camera, lens, view transform and finish.
python3 Benchmarks/gold/blind.py FINAL.png "REAL_GLOB" OUT_SHEET.jpg OUT_KEY.json [--seed 5]
Tiles are 640x416 at the frame's own pixel scale (no resizing), numbered; the key says which are rendered and what each shows."""
import glob, json, random, sys, zlib, numpy as np, cv2, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from finish import finish

W, H = 640, 416
# our crops: (x, y, what the 3D content is)
OURS = [(960, 700, "car rear: 3D car on 3D road"), (150, 1180, "near road: 3D asphalt, lane paint"), (0, 640, "barrier row: scanned 3D barriers on 3D road"),
        (1700, 1150, "near road right: 3D asphalt, car shadow edge"), (760, 120, "lamp posts: 3D posts against the photographed sky"), (1500, 640, "mid road: 3D road and paint meeting the photographed road")]
# real crops: positions inside each real view
REAL = [(960, 900), (200, 1100), (0, 620), (1700, 1000), (800, 200), (1500, 640), (300, 700), (1300, 800), (1800, 500)]

a = sys.argv[1:]; seed = int(a[a.index("--seed") + 1]) if "--seed" in a else 5
final = cv2.imread(a[0]); tiles = []
for x, y, what in OURS:
    tiles.append((finish(final, 11)[y:y + H, x:x + W], {"rendered": True, "what": what}))
for i, f in enumerate(sorted(glob.glob(a[1]))):
    im = finish(cv2.imread(f), zlib.crc32(os.path.basename(f).encode())); x, y = REAL[i % len(REAL)]
    tiles.append((im[y:y + H, x:x + W], {"rendered": False, "what": "photograph: " + os.path.basename(f)}))
rnd = random.Random(seed); rnd.shuffle(tiles); tiles = tiles[:15]
cols = 5; rows = (len(tiles) + cols - 1) // cols; sheet = np.zeros((rows * H, cols * W, 3), np.uint8); key = {}
for i, (t, k) in enumerate(tiles):
    r, c = divmod(i, cols); sheet[r * H:(r + 1) * H, c * W:(c + 1) * W] = t
    cv2.rectangle(sheet, (c * W, r * H), ((c + 1) * W - 1, (r + 1) * H - 1), (0, 0, 0), 2)
    cv2.putText(sheet, str(i + 1), (c * W + 12, r * H + 40), 0, 1.2, (0, 0, 0), 5); cv2.putText(sheet, str(i + 1), (c * W + 12, r * H + 40), 0, 1.2, (255, 255, 255), 2)
    key[str(i + 1)] = k
for q in (90, 85, 80, 75):
    cv2.imwrite(a[2], sheet, [cv2.IMWRITE_JPEG_QUALITY, q])
    if os.path.getsize(a[2]) < 3.9e6:
        break
json.dump(key, open(a[3], "w"), indent=1); print(a[2], sheet.shape, round(os.path.getsize(a[2]) / 1e6, 2), "MB")
