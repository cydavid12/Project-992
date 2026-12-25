"""python3 sheet.py out.jpg width a.png b.jpg ... : stack pictures at equal width (labels = file names). '--row' puts them side by side at equal height."""
import sys, os, cv2, numpy as np
a = [x for x in sys.argv[1:] if x != "--row"]; row = "--row" in sys.argv; W = int(a[1]); I = []
for f in a[2:]:
    f, _, lab = f.partition("="); i = cv2.imread(f)
    if i is None: print("missing", f); continue
    k = W / (i.shape[0] if row else i.shape[1]); i = cv2.resize(i, None, fx=k, fy=k, interpolation=cv2.INTER_AREA); i = i[:, :W] if not row else i[:W]; t = lab or os.path.basename(f)[:-4]; cv2.putText(i, t, (8, 24), 0, .65, (0, 0, 0), 4, cv2.LINE_AA); cv2.putText(i, t, (8, 24), 0, .65, (255, 255, 255), 1, cv2.LINE_AA); I.append(i)
if row: h = min(i.shape[0] for i in I); o = np.hstack([i[:h] for i in I])
else: w = min(i.shape[1] for i in I); o = np.vstack([i[:, :w] for i in I])
cv2.imwrite(a[0], o, [cv2.IMWRITE_JPEG_QUALITY, 90])
