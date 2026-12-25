"""Performance report from the runtime's capture log. Only a run on the Mac says anything about the Mac.
    python3 Runtime/lab/perf.py perf.csv [more.csv] [--out Runtime/lab/PERFORMANCE.md] [--target 30]
Log: first line `# {"machine","chip","memory_gb","os","preset","resolution","engine","adapter","commit","slug","condition","seed","power":"battery|mains"}` as JSON, then CSV with the header
time_s,frame_ms,cpu_ms,gpu_ms,ram_mb,vram_mb,draw_calls,primitives,thermal,event    (thermal 0 nominal, 1 fair, 2 serious, 3 critical = ProcessInfo.thermalState; event: free text such as tile_load; empty = not measured)"""
import argparse, csv, json
import numpy as np

def read(p):
    f = open(p); head = f.readline(); meta = json.loads(head[1:]) if head.startswith("#") else {}
    if not meta: f.seek(0)
    return meta, list(csv.DictReader(f))

def col(R, k): return np.array([float(r[k]) if r.get(k) not in (None, "") else np.nan for r in R])

def report(p, target):
    m, R = read(p); T, F = col(R, "time_s"), col(R, "frame_ms"); lim = 1000 / target; ok = T > T[0] + 10; W = F[ok] if ok.sum() > 100 else F; S = "llvmpipe" in m.get("adapter", "llvmpipe" if not m else ""); L = [f"## {m.get('slug', '?')}, {m.get('condition', '?')}, preset {m.get('preset', '?')}", ", ".join(f"{k} {v}" for k, v in m.items() if k not in ("slug", "condition", "preset")) or "**No machine data in the log: this run cannot be used.**"]
    if S or not m: L.append("**Not a Mac measurement. Do not quote these times.**")
    span = T[-1] - T[0]; L += [f"{len(F)} frames in {span / 60:.1f} min; the first 10 s are left out.", "", "| Frame time | p50 | p90 | p95 | p99 | p99.9 | worst | over %.1f ms |" % lim, "|---|---|---|---|---|---|---|---|"]
    for k, n in (("frame_ms", "whole frame"), ("cpu_ms", "processor"), ("gpu_ms", "graphics")):
        v = col(R, k); v = v[ok] if ok.sum() > 100 else v; v = v[np.isfinite(v)]; L.append(f"| {n} | " + (" | ".join(f"{q:.1f}" for q in np.percentile(v, (50, 90, 95, 99, 99.9, 100))) + f" | {100 * (v > lim * 1.05).mean():.2f} % |" if len(v) else "not measured |" + " |" * 6))
    for k, n in (("ram_mb", "Memory"), ("vram_mb", "Graphics memory")):
        v = col(R, k); q = np.isfinite(v)
        if not q.any(): L.append(f"\n{n}: not measured."); continue
        g = np.polyfit(T[q] / 3600, v[q], 1)[0] if span > 600 and q.sum() > 10 else None; L.append(f"\n{n}: peak {np.nanmax(v):.0f} MB, end {v[q][-1]:.0f} MB, " + (f"growth {g:+.0f} MB per hour." if g is not None else "run too short for growth (10 min needed)."))
    th = col(R, "thermal"); q = np.isfinite(th); L.append("\nThermal: " + (", ".join(f"{n} {100 * (th[q] == i).mean():.0f} %" for i, n in enumerate(("nominal", "fair", "serious", "critical"))) if q.any() else "not measured") + ".")
    if span > 600: a, b = F[T < T[0] + 130][-200:], F[T > T[-1] - 120]; L.append(f"Slow-down from heat: median {np.median(a):.1f} ms in minute 2, {np.median(b):.1f} ms at the end.")
    w = np.argsort(-F)[:8]; L += ["", "Worst frames: " + "; ".join(f"{F[i]:.0f} ms at {T[i]:.1f} s" + (f" ({R[i]['event']})" if R[i].get("event") else "") for i in sorted(w)) + "."]
    good = np.percentile(W, 99) <= lim * 1.05 and (not q.any() or np.nanmax(th) < 2)
    if span > 600 and np.isfinite(col(R, "ram_mb")).sum() > 10 and np.polyfit(T / 3600, np.nan_to_num(col(R, "ram_mb"), nan=np.nanmean(col(R, "ram_mb"))), 1)[0] > 200: L.append("\n**Memory grows by more than 200 MB per hour: it will not last as a wallpaper.**")
    L.append(f"\n**{'Meets' if good else 'Misses'} {target} fps** (rule: 99 % of frames within {lim * 1.05:.1f} ms, thermal state never serious" + (")." if q.any() else "; thermal state unknown).")); return "\n".join(L)

if __name__ == "__main__":
    a = argparse.ArgumentParser(); a.add_argument("logs", nargs="+"); a.add_argument("--out"); a.add_argument("--target", type=float, default=30); a = a.parse_args(); t = "# Performance\n\n" + "\n\n".join(report(p, a.target) for p in a.logs) + "\n"; print(t) if not a.out else open(a.out, "w").write(t)
