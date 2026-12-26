"""Speed over a lap, before above after: python3 speed_curve.py before.json after.json out.png      (files of speed.gd out=...)"""
import json, sys
import numpy as np
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
S = [("before", "#8a8f98", sys.argv[1]), ("after", "#c2410c", sys.argv[2])]; f, ax = plt.subplots(2, 1, figsize=(12.8, 6.4), sharex=True, sharey=True, dpi=110)
for a, (n, c, p) in zip(ax, S):
    q = np.array([x for x in json.load(open(p))["curve"] if x[1] >= 0]); k, v = q[:, 1], q[:, 2]; m = v > 2; a.fill_between(k, v, color=c, alpha=.18, lw=0); a.plot(k, v, color=c, lw=1.2)
    a.set_title(f"{n}: median {np.median(v[m]):.0f} km/h, top {v.max():.0f}, {100 * np.mean(np.abs(v[m] - np.median(v[m])) < 5):.0f} % of the time within 5 km/h of the median, {len(q) / 120:.0f} min", loc="left", fontsize=10); a.grid(axis="y", color="#e5e7eb", lw=.6); a.set_ylabel("km/h"); [a.spines[s].set_visible(False) for s in ("top", "right")]
for x0, x1, n in ((3.5, 8.8, "MacArthur Causeway"), (20.8, 25.2, "Julia Tuttle Causeway")):
    for a in ax: a.axvspan(x0, x1, color="#0ea5e9", alpha=.07, lw=0)
    ax[0].text((x0 + x1) / 2, 156, n, ha="center", fontsize=8, color="#475569")
ax[0].set_ylim(0, 165); ax[1].set_xlim(0, 29.8); ax[1].set_xlabel("kilometre of the lap"); f.tight_layout(); f.savefig(sys.argv[3])
