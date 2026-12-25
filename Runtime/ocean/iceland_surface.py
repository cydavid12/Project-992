"""Surface meshes for Iceland frames from baked shore states: python3 iceland_surface.py NAME seconds quality [seconds ...]"""
import glob, math, os, sys, time
import numpy as np
from iceland_bake import CACHE, make, sea, bed
import water_ocean_mesh as M

if __name__ == "__main__":
    name, qual = sys.argv[1], float(sys.argv[2]); zb, dx, o, ang, step = bed(); d0 = float(-np.median(zb[:, :45])); s = sea(zb.shape[0], dx, ang, d0); C = np.load(os.path.join(CACHE, "iceland_cams.npz"))["cams"]
    for t in map(float, sys.argv[3:]):
        w = time.time(); st = np.load(os.path.join(CACHE, "%s_%06d.npz" % (name, round(1000 * t / 10) * 10))) if os.path.exists(os.path.join(CACHE, "%s_%06d.npz" % (name, round(100 * t) * 10))) else np.load(min(glob.glob(os.path.join(CACHE, name + "_[0-9]*.npz")), key=lambda f: abs(int(f[-10:-4]) - 1000 * t)))
        f = t * 1.5; i = int(f); a = f - i; c = C[i % 90] * (1 - a) + C[(i + 1) % 90] * a if i < 89 else C[89]; p = c[:3, 3]; fw = -c[:3, 2]; yaw = math.atan2(fw[1], fw[0])
        S = M.surface(s, float(st["t"]), p, yaw - .12, .78, st, near=28, quality=qual); np.savez(os.path.join(CACHE, "%s_mesh_%05d.npz" % (name, round(t * 100))), **S)
        if "sp" in st.files and len(st["sp"]):                      # drops of this lap and of the laps ahead
            g = st["sp"]; ca, sa = math.cos(ang), math.sin(ang); W = np.c_[o[0] + g[:, 0] * ca - g[:, 1] * sa, o[1] + g[:, 0] * sa + g[:, 1] * ca, g[:, 2]]; W = np.concatenate([W + step * k for k in range(-1, 3)]); R = np.tile(st["sr"], 4); d = W[:, :2] - p[:2]; k = (d @ fw[:2] > 0) & (np.hypot(*d.T) < 1500); np.savez(os.path.join(CACHE, "%s_spray_%05d.npz" % (name, round(t * 100))), p=W[k], r=R[k]); print("drops", k.sum())
        print("mesh %.2f: %d vertices, %.0f s, z %.2f..%.2f, foam %.3f, camera %s" % (t, len(S["co"]), time.time() - w, S["co"][:, 2].min(), S["co"][:, 2].max(), S["foam"].mean(), p.round(1)))
