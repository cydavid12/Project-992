"""Edge crawl against the truth. python3 edges.py OUT run run ... : OUT/truth and OUT/mask must exist (edges.gd). Numbers in 8-bit levels of brightness, per kind of thin thing.
crawl: mean change from picture to picture of (picture - truth), so real movement does not count.  flicker: share of pixels whose error jumps by more than 6 levels and comes back at once.
error: rms of (picture - truth).  too dark/bright: mean of (picture - truth), shows things drawn too thick or too thin.  OUT/<run>_crawl.png: where (1 level = 12)."""
import sys, glob, os, numpy as np
from PIL import Image
L = np.float32([.2126, .7152, .0722]); KIND = dict(rail=(1, 0, 0), post=(0, 1, 0), sign=(0, 0, 1), wire=(1, 1, 0), mast=(1, 0, 1), fence=(0, 1, 1), paint=(1, 1, 1), leaf=(1, .5, 0), frond=(.5, 1, 0))
def files(d): return sorted(glob.glob(os.path.join(d, "[0-9]*.png")))
def rgb(f): return np.asarray(Image.open(f).convert("RGB"), np.float32)
def grow(m): p = np.pad(m, 1); return np.max([p[1 + y:p.shape[0] - 1 + y, 1 + x:p.shape[1] - 1 + x] for y in (-1, 0, 1) for x in (-1, 0, 1)], 0)
def measure(out, run, T, M):
    E = np.stack([rgb(f) @ L for f in files(os.path.join(out, run))]) - T; d = np.diff(E, axis=0); b = np.where(d[1:] * d[:-1] < 0, np.minimum(abs(d[1:]), abs(d[:-1])), 0); R = {}
    for k, m in M.items():
        if m.sum() < 50: continue
        R[k] = (abs(d)[m[1:]].mean(), 100 * (b[m[1:-1]] > 6).mean(), np.sqrt((E[m] ** 2).mean()), E[m].mean())
    Image.fromarray(np.clip(abs(d).mean(0) * 12, 0, 255).astype(np.uint8)).save(os.path.join(out, run + "_crawl.png")); return R
def main():
    out, runs = sys.argv[1], sys.argv[2:]; T = np.stack([rgb(f) @ L for f in files(out + "/truth")]); C = np.stack([rgb(f) for f in files(out + "/mask")]) / 255; hit = C.max(-1) > .06
    # a colour mixed with black keeps its hue: the kind is the nearest pure hue
    H = C / np.maximum(C.max(-1, keepdims=True), 1e-3); names = list(KIND); near = np.argmin(np.stack([((H - np.float32(KIND[k])) ** 2).sum(-1) for k in names]), 0)
    M = {k: np.stack([grow(x) for x in (hit & (near == i))]) for i, k in enumerate(names)}; M["all thin"] = np.any(list(M.values()), 0)
    print("%-10s %-10s %7s %9s %7s %7s" % ("run", "kind", "crawl", "flicker %", "error", "mean")); 
    for r in runs:
        for k, v in measure(out, r, T, M).items(): print("%-10s %-10s %7.2f %9.2f %7.2f %+7.2f" % (r, k, *v))
if __name__ == "__main__": main()
