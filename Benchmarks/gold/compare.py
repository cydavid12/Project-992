"""Numbers and crops for an A/B of two renders of the same frame (photographic layer against its 3D replacement).
python3 Benchmarks/gold/compare.py A.png B.png OUT.jpg x0,x1,y0,y1 [more boxes]   boxes in pixels of A; B may be a crop: --offset X,Y"""
import sys, cv2, numpy as np
a, b, out = cv2.imread(sys.argv[1]), cv2.imread(sys.argv[2]), sys.argv[3]
args = sys.argv[4:]; ox = oy = 0
if "--offset" in args:
    i = args.index("--offset"); ox, oy = [int(v) for v in args[i + 1].split(",")]; del args[i:i + 2]
tiles = []
for box in args:
    x0, x1, y0, y1 = [int(v) for v in box.split(",")]
    A, B = a[y0:y1, x0:x1], b[y0 - oy:y1 - oy, x0 - ox:x1 - ox]
    hp = lambda im: (im.astype(np.float32) - cv2.GaussianBlur(im.astype(np.float32), (0, 0), 3)).std()
    print(box, "A rgb", A.reshape(-1, 3).mean(0)[::-1].round(1), "B rgb", B.reshape(-1, 3).mean(0)[::-1].round(1),
          "| contrast A %.1f B %.1f | fine detail A %.2f B %.2f" % (A.std(), B.std(), hp(A), hp(B)))
    tiles.append(np.vstack([A, B]))
h = max(t.shape[0] for t in tiles)
cv2.imwrite(out, np.hstack([np.pad(t, ((0, h - t.shape[0]), (0, 6), (0, 0))) for t in tiles]), [cv2.IMWRITE_JPEG_QUALITY, 93])
