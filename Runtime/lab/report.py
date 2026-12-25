"""Newest capture of every run -> DEFECTS.md, trend.csv, blind sheets and pictures in Handoff/renders/lab. Scores need a written verdict by someone who looked (verdicts.json); faults cap them."""
import csv, glob, json, os, re, sys
import numpy as np
from PIL import Image
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); sys.path[:0] = [ROOT + "/Effects", HERE]
import photo_judge as J
LAB, REF, PIC = ROOT + "/cache/lab", ROOT + "/cache/photoref/lab", ROOT + "/Handoff/renders/lab"
RUBRIC = dict(architecture=20, lighting=20, materials=15, geography=15, vehicle=10, movement=10, detail=5, stability=5); GOAL = 95        # Runtime/CONTRACT.md; per place, never averaged
VIEWS = "architecture materials light glass geography car detail traffic weather stability performance photograph".split()       # each reviewed on its own, in words
BUILD = {"building " + k: v for k, v in dict(missing="geography", proportions="architecture", foundation="architecture", material="materials", windows="architecture", floors="architecture", glass="materials", stretched="materials", clone="materials", **{"flat facade": "architecture"}).items()}
PART = {**dict.fromkeys("hole floating intersect zfight roadstep camera".split(), "architecture"), **dict.fromkeys("material stretch blurry repeat".split(), "materials"), "flat": "detail", **dict.fromkeys("blown crushed banding tone".split(), "lighting"), **dict.fromkeys(["jagged", "pop", "flicker", "shimmer", "stairs", "edge shimmer"], "stability"), **dict.fromkeys("collision stuck teleport".split(), "movement"), **BUILD}
TONE = "p1 p5 p50 p95 p99 chroma_dark chroma_mid chroma_bright sky_ground shadow_warm".split(); TEX = "far1 far2 far4 far8 road1 road2 road4 road8 empty floor edge local mirror".split()
WHAT = {**J.WHAT, "local": "local contrast (32 px pieces)", "mirror": "reflection: how much the lower part mirrors the upper part"}


def measure(p):
    a = J.load(p); m = J.measure(a); Y = a @ np.array([.2126, .7152, .0722], np.float32) * 255; m["local"] = float(np.median(J.tiles(Y, 32).std(-1))); h = Y.shape[0] // 2; best = 0
    up = J.blur(Y[:h], 5)[::-1]; lo = J.blur(Y[h:2 * h], 5)                       # brightness by column, upper half turned over against the lower half at several offsets
    for s in range(0, h // 2, 12): u, v = up[s:s + h // 2], lo[:h // 2]; u, v = u - u.mean(1, keepdims=True), v - v.mean(1, keepdims=True); best = max(best, float((u * v).sum() / (np.sqrt((u ** 2).sum() * (v ** 2).sum()) + 1e-6)))
    m["mirror"] = best; return m


# real photographs of the place itself, taken along the road (Runtime/recon/refs_manifest.csv, chase = 2; fetch: python3 Runtime/recon/refs_fetch.py get miami)
PLACE = {"miami_day": ("miami", ("street_day", "road_day", "traffic_day", "architecture_day")), "miami_night": ("miami", ("night_night",)), "miami_wet": ("miami", ("wet_night",))}


def photos(s):
    if s not in PLACE: return sorted(glob.glob(f"{REF}/{s}/*.png"))
    pl, kinds = PLACE[s]; return [p for r in csv.DictReader(open(ROOT + "/Runtime/recon/refs_manifest.csv", encoding="utf-8")) if r["place"] == pl and r["chase"] == "2" and r["file"].startswith(kinds) and r["weather"] != "storm" and os.path.exists(p := f"{ROOT}/cache/refs/{pl}/{r['file']}")]


def pairs(rows, out):
    """Sheet: our capture on the left, the real place on the right. rows: [(capture, photograph, title)]"""
    from PIL import ImageDraw, ImageOps
    S = Image.new("RGB", (5124, 1464 * len(rows)), (20, 20, 20))
    for i, (a, b, t) in enumerate(rows):
        for k, p in enumerate((a, b)): S.paste(ImageOps.fit(Image.open(p).convert("RGB"), (2560, 1440), Image.LANCZOS, centering=(.5, .6)), (k * 2564, i * 1464 + 22))
        ImageDraw.Draw(S).text((6, i * 1464 + 5), t, fill=(240, 240, 240))
    S.save(out, quality=92)


def ranges():
    f = HERE + "/refs_measured.json"; S = json.load(open(HERE + "/refs.json")); O = json.load(open(f)) if os.path.exists(f) else {}
    from multiprocessing import Pool
    S = {**S, **PLACE}
    for s in S:
        ps = photos(s)
        if s in O or not ps: continue
        with Pool(4) as p: M = p.map(measure, ps)
        O[s] = {"photographs": len(ps), **{k: [round(float(v), 3) for v in np.nanpercentile([m[k] for m in M], (10, 50, 90))] for k in WHAT}}
    json.dump(O, open(f, "w"), indent=0); return O


def compare(png, light, refs, R):
    """Tone and colour against real camera pictures of this light, texture and reflections against the matching place type. Worst first."""
    m = measure(png); T = json.load(open(J.REAL))[light]; out = []
    for k in TONE + TEX:
        lo, mid, hi = (T if k in TONE else R[refs])[k]; v = m[k]; half = max((hi - lo) / 2, J.LEAST.get(k, .02 * abs(mid) + .1)); g = (v - hi) / half if v > hi else (v - lo) / half if v < lo else 0
        if g == g and abs(g) > .05: out.append((round(float(g), 2), WHAT[k], round(v, 2), lo, mid, hi))
    return sorted(out, key=lambda r: -abs(r[0]))


def unfit(run):
    """Why a capture may not be scored or shown ("No pixels, ever", Runtime/CONTRACT.md); empty = it may."""
    why = [] if run["size"][0] >= 2560 and run["size"][1] >= 1440 else [f"only {run['size'][0]}x{run['size'][1]}"]
    for s in run["shots"]:
        q = s.get("quality")
        if s.get("skipped"): continue
        if not q: why.append("quality not recorded"); continue
        why += ["automatic quality on"] * bool(q["automatic"]) + [f"preset {q['preset']}"] * (q["preset"] != "ultra") + [f"3D scale {q['scale']:.2f}"] * (q["scale"] < .999) + [f"{s.get('history', 0)} frames of history"] * (s.get("history", 0) < 48)
    return list(dict.fromkeys(why))


def fit(o): return not unfit(json.load(open(o + "/run.json")))


def newest():
    D = {}
    for o in sorted(glob.glob(LAB + "/[0-9]*_*")):
        if os.path.exists(o + "/defects.json") and fit(o): D[json.load(open(o + "/job.json"))["id"]] = o
    return D


def history():
    """All captures per run, oldest first."""
    H = {}
    for o in sorted(glob.glob(LAB + "/[0-9]*_*")):
        if os.path.exists(o + "/defects.json") and fit(o): H.setdefault(json.load(open(o + "/job.json"))["id"], []).append(o)
    return H


def summary(o):
    D = [d for d in json.load(open(o + "/defects.json")) if not d.get("standin")]; c = {}
    for d in D: c.setdefault(d["kind"], []).append(d["severity"])
    N = json.load(open(o + "/numbers.json")) if os.path.exists(o + "/numbers.json") else {}
    return {k: sum(v) for k, v in c.items()}, N, json.load(open(o + "/run.json"))


def regressions(R):
    """Newest capture against the one before: what got worse, what got better, and a picture pair of every shot."""
    L = ["# Before and after", "Newest capture against the one before it, same cameras and seed. **WORSE** means: the track that changed it repairs it or rolls it back. Speed is only compared between runs on a real graphics processor.", ""]
    for i, h in history().items():
        if len(h) < 2: L.append(f"- {i}: only one capture so far"); continue
        (a, na, ra), (b, nb, rb) = summary(h[-2]), summary(h[-1]); w = []; g = []
        if ra["size"] != rb["size"]: L.append(f"- {i}: picture sizes differ, not compared"); continue
        for k in sorted(set(a) | set(b)): x, y = a.get(k, 0), b.get(k, 0); (w if y > x * 1.15 + 2 else g if x > y * 1.15 + 2 else []).append(f"{k} {x:.0f} to {y:.0f}")
        for s in nb:
            if s in na and abs(nb[s].get("edge_wobble", 0) - na[s].get("edge_wobble", 0)) > .03: (w if nb[s]["edge_wobble"] > na[s]["edge_wobble"] else g).append(f"{s} edge wobble {na[s]['edge_wobble']} to {nb[s]['edge_wobble']} px")
        for s in rb["job"]["shots"]:                      # fewer faults do not count as better when murk or darkness hides them
            P = [f"{o}/{s['id']}_still0.png" for o in h[-2:]]
            if rb["job"].get("refs") in R and all(map(os.path.exists, P)):
                t = [sum(abs(c[0]) for c in compare(x, s["light"], rb["job"]["refs"], R)) for x in P]
                if t[1] > t[0] * 1.1 + 1: w.append(f"{s['id']} moved away from real photographs, {t[0]:.1f} to {t[1]:.1f}")
        L.append(f"\n## {i}: {'**WORSE**' if w else 'not worse'} ({ra['job']['commit']} to {rb['job']['commit']})"); L += ["- worse: " + "; ".join(w)] * bool(w) + ["- better: " + "; ".join(g)] * bool(g)
        for s in rb["job"]["shots"]:
            p, q = (f"{o}/{s['id']}_still0.png" for o in h[-2:])
            if not (os.path.exists(p) and os.path.exists(q)): continue
            if rb["job"].get("refs") in R: t = [sum(abs(c[0]) for c in compare(x, s["light"], rb["job"]["refs"], R)) for x in (p, q)]; L.append(f"- `{s['id']}` distance from real photographs {t[0]:.1f} to {t[1]:.1f}" + (" **worse**" if t[1] > t[0] * 1.1 + 1 else "") + f" ([pair](../../Handoff/renders/lab/ba_{s['id']}.jpg))")
            A, B = Image.open(p).convert("RGB"), Image.open(q).convert("RGB"); S = Image.new("RGB", (A.width + B.width + 6, A.height)); S.paste(A, (0, 0)); S.paste(B, (A.width + 6, 0)); S.save(f"{PIC}/ba_{s['id']}.jpg", quality=92)
    open(HERE + "/REGRESSIONS.md", "w").write("\n".join(L) + "\n")


def main():
    D = newest(); R = ranges(); V = json.load(open(HERE + "/verdicts.json")) if os.path.exists(HERE + "/verdicts.json") else {}; os.makedirs(PIC, exist_ok=True); G = {}; L = []; soft = None; notes = set(); score = []
    out = {os.path.basename(o): unfit(json.load(open(o + "/run.json"))) for o in glob.glob(LAB + "/[0-9]*_*") if os.path.exists(o + "/run.json")}; out = {k: v for k, v in sorted(out.items()) if v}
    if out: notes.add(f"{len(out)} older captures are private working pictures and are neither scored nor shown (" + "; ".join(sorted({w for v in out.values() for w in v})) + ")")
    for f in glob.glob(PIC + "/d_*.jpg"): os.remove(f)
    for i, o in D.items():
        run = json.load(open(o + "/run.json")); job = run["job"]; soft = run["adapter"]; notes |= {n.split(": ", 1)[-1] for n in run["notes"]}; every = json.load(open(o + "/defects.json")); rows = [d for d in every if not d.get("standin")]; left = getattr(main, "left", 0) + len(every) - len(rows); main.left = left
        for d in rows: k = (d["owner"], d["kind"], re.sub(r"\d+", "#", d["object"]) if d["kind"] not in ("blown", "crushed", "banding", "camera", "shimmer", "jagged") else ""); G.setdefault(k, []).append((d, i, o, job))
        cap = dict(RUBRIC); seen = {}
        for d in rows: k = "detail" if d["kind"] in ("intersect", "zfight", "floating") and d["owner"] in ("nature", "cast", "streets") else PART.get(d["kind"]); seen.setdefault((k, d["kind"], d["owner"]), []).append(d["severity"])      # one kind of fault from one track lowers the limit once
        for (k, _, _), s in seen.items():
            if k: cap[k] -= max(s) / 10 * RUBRIC[k] * .25
        cap = {k: max(0, round(v, 1)) for k, v in cap.items()}; v = V.get(i, {}); v = v if v.get("stamp") == os.path.basename(o) else {}; sc = {k: min(cap[k], v["scores"][k]) for k in RUBRIC} if v else None
        L.append(f"\n### {i}: {job['condition']}, seed {job['seed']}, hour {job['hour']}, commit {job['commit']}, 3D scale {run['scale_3d']:.2f}{'' if run['scale_3d'] < .9 else ' (the shipped balanced preset draws at less and looks softer)'}\n" + (f"**{sum(sc.values()):.0f} / 100** (" + ", ".join(f"{k} {sc[k]:g}/{RUBRIC[k]}" for k in RUBRIC) + f"), goal {GOAL}. Reviewer: {v['reviewer']}\n\n" + "\n".join(f"- **{k}**: {v['views'].get(k, 'not reviewed')}" for k in VIEWS) if v else "Not scored: the world is a stand-in (boxes), there is nothing to judge yet beyond light and rendering." if any("world" in ((x["frames"]["still"][0].get("state") or {}).get("standins") or []) for x in run["shots"] if not x.get("skipped")) else f"Not scored: nobody has written a verdict for this capture. Upper limit from the faults found: {sum(cap.values()):.0f}.") + "\n")
        for s in job["shots"]:
            p = f"{o}/{s['id']}_still0.png"
            if not os.path.exists(p): continue
            Image.open(p).convert("RGB").save(f"{PIC}/{s['id']}.jpg", quality=92); c = compare(p, s["light"], job["refs"], R) if job.get("refs") in R else []; L.append(f"- `{s['id']}`: {len(c)} of {len(TONE + TEX)} numbers outside the range of real photographs; worst: " + "; ".join(f"{n} {v:g} (real {a:g} to {b:g})" for g, n, v, a, _, b in c[:4])); N = (json.load(open(o + "/numbers.json")).get(s["id"]) or {}).get("kinds") if os.path.exists(o + "/numbers.json") else None
            if N: L.append(f"\n  Edges at {run['size'][0]}x{run['size'][1]} (limits: one-pixel edges 55 %, wobble 0.21 px, shimmer 1 % of contrast)\n\n  | thing | one-pixel edges | wobble px | shimmer % | frames |\n  |---|---|---|---|---|\n" + "\n".join(f"  | {k} | {100 * v['one_pixel_edges']:.0f} % | {v['wobble_px'] if v['wobble_px'] is not None else 'too few straight edges'} | {100 * v['shimmer']:.2f} | {v['frames'] + 2} |" if v["shimmer"] is not None else f"  | {k} | {100 * v['one_pixel_edges']:.0f} % | {v['wobble_px']} | not measured | |" for k, v in N.items()) + "\n")
        score.append([job["stamp"], job["commit"], i, len(rows), round(sum(d["severity"] for d in rows), 1), round(sum(sc.values()), 1) if sc else "", *[sum(d["kind"] == k for d in rows) for k in PART]])
    # faults seen by eye: eye.json, {owner, severity, text, run, shot, stamp, pos?, box?, fixed?}; they stay until someone looks again and sets "fixed"
    for e in json.load(open(HERE + "/eye.json")) if os.path.exists(HERE + "/eye.json") else []:
        if e.get("fixed"): continue
        o = D.get(e["run"]); d = dict(e, kind="by eye", object="", pos=e.get("pos"), shot=f"{e['run']}_{e['shot']}"); src = o and f"{o}/{d['shot']}_still0.png"
        if e.get("pic") and o: Image.open(f"{ROOT}/{e['pic']}").convert("RGB").save(f"{o}/crops/eye_{len(G)}.jpg", quality=88); d["crop"] = f"crops/eye_{len(G)}.jpg"
        elif src and os.path.exists(src):
            a = Image.open(src).convert("RGB"); a = a.crop(e["box"]) if e.get("box") else a; k = max(1, 500 // a.width); a.resize((a.width * k, a.height * k), Image.LANCZOS).save(f"{o}/crops/eye_{len(G)}.jpg", quality=88); d["crop"] = f"crops/eye_{len(G)}.jpg"
        if o: G[(e["owner"], "by eye", e["text"])] = [(d, e["run"], o, json.load(open(o + "/job.json")))]
    q = sorted(G.items(), key=lambda kv: -(max(d["severity"] for d, *_ in kv[1]) + min(2, .5 * np.log2(len(kv[1])))))
    T = ["# What is still wrong", f"{len(q)} kinds of fault, {sum(map(len, G.values()))} places, from {len(D)} runs. Rendered by: {soft}." + (" **This is a software rasteriser: the picture is what the engine draws, but frame times mean nothing.**" if soft and "llvmpipe" in soft else ""), *([f"{main.left} faults on declared stand-ins (box cars, box city, made-up traffic) are left out: they will be replaced."] if main.left else []), "Reproduce: the command in the row. Coordinates: x east, y up, z = -north, metres. How the checks work and what they cannot see: `API.md`.", *(["\nLimits of these captures: " + "; ".join(sorted(notes)) + "."] if notes else []), "", "| # | Track | Sev. | Fault (worst example) | Places | Where | Picture | Reproduce |", "|---|---|---|---|---|---|---|---|"]
    for n, (k, L2) in enumerate(q[:60], 1):
        d, i, o, job = max(L2, key=lambda r: (r[0].get("crop") is not None, r[0]["severity"])); pic = ""
        if d.get("crop") and n <= 30: pic = f"d_{n:02d}_{d['kind'].replace(' ', '_')}.jpg"; Image.open(f"{o}/{d['crop']}").save(f"{PIC}/{pic}", quality=85); pic = f"[{d['kind']}](../../Handoff/renders/lab/{pic})"
        T.append(f"| {n} | **{k[0]}** | {d['severity']} | {d['text']} | {len(L2)} | {d['pos'] or 'whole picture'} | {pic} | `lab.py run --only {i} --shots {d['shot'].removeprefix(i + '_')}` |")
    open(HERE + "/DEFECTS.md", "w").write("\n".join(T) + "\n\n## Scores and comparison with real photographs\n" + "\n".join(L) + "\n"); f = HERE + "/trend.csv"; old = list(csv.reader(open(f)))[1:] if os.path.exists(f) else []; have = {(r[0], r[2]) for r in old}
    csv.writer(open(f, "w"), lineterminator="\n").writerows([["stamp", "commit", "run", "faults", "severity_sum", "score", *PART]] + old + [s for s in score if (s[0], s[2]) not in have]); print(f"{len(q)} kinds of fault; DEFECTS.md, trend.csv, {PIC}")
    regressions(R)
    for i, o in D.items():
        job = json.load(open(o + "/job.json")); st = [p for s in job["shots"] if os.path.exists(p := f"{o}/{s['id']}_still0.png")]
        if job.get("refs") in R and st: sheet(st, photos(job["refs"]), f"{o}/blind.jpg")


def sheet(st, real, out, each=8, seed=5):
    """Shuffled equal numbers of real and rendered pieces at the same pixel size. Judge first, then open the key."""
    g = np.random.default_rng(seed); a = [(c, "render " + os.path.basename(p)) for p in st for c in J.crops(p, -(-each // len(st)), g, 300, 1280)][:each]; b = [(J.crops(real[i], 1, g, 300, 1280)[0], "real " + os.path.basename(real[i])) for i in (g.permutation(len(real)).tolist() * 3)[:len(a)]]; k = a + b; k = [k[i] for i in g.permutation(len(k))]; S = Image.new("RGB", (4 * 308, -(-len(k) // 4) * 308), (128,) * 3)
    for i, (c, _) in enumerate(k): S.paste(c, (i % 4 * 308 + 4, i // 4 * 308 + 4))
    S.save(out, quality=92); json.dump({i + 1: t for i, (_, t) in enumerate(k)}, open(out[:-4] + ".key.json", "w"), indent=1)


if __name__ == "__main__": main()
