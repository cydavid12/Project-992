#!/usr/bin/env python3
"""Measures our pictures against real Miami pictures of the same light and says which way to turn which knob.
  calibrate.py build                        real ranges per light from cache/refs/miami and cache/reference -> real.json (numbers only, committed)
  calibrate.py check pic.jpg --light day    gaps in spreads of the real pictures, worst first, with the owner and the change -> also --json out.json
Light: day overcast dusk night wet_night. Every value is a ratio, a colour direction or a texture strength inside one picture, so the exposure and
white balance of the camera matter little. Real range = median and robust spread; a gap below 1 is inside what real cameras show."""
import csv, glob, json, os, pathlib, sys
import numpy as np
from PIL import Image
from scipy import ndimage as ndi
H = pathlib.Path(__file__).resolve().parent; R = H.parents[1]; sys.path.insert(0, str(R / 'Effects')); import photo_judge as J
CAR = (.27, .36, .73, .97)      # our Porsche in the chase view: left out of every zone
def zones(rgb, car):
    L, Y = J.lab(rgb); h, w = Y.shape; yy, xx = np.mgrid[0:h, 0:w]; u, v = xx / w, yy / h; free = np.ones((h, w), bool)
    if car: free = ~((u > CAR[0]) & (u < CAR[2]) & (v > CAR[1]) & (v < CAR[3]))
    c = np.hypot(L[..., 1], L[..., 2]); hue = np.degrees(np.arctan2(L[..., 2], L[..., 1])) % 360; g = ndi.gaussian_gradient_magnitude(L[..., 0], 1.2)
    sky = free & (v < .5) & (g < 1.6) & ((L[..., 2] < 4) | (L[..., 0] > 80)); lab, n = ndi.label(sky)
    top = np.unique(lab[:max(2, h // 40)]); sky = np.isin(lab, top[top > 0]) if n else sky & False
    road = free & (v > .66) & (c < 16); lab, n = ndi.label(ndi.binary_opening(road, iterations=2))
    if n: s = ndi.sum(road, lab, range(1, n + 1)); road = lab == 1 + int(np.argmax(s))
    green = free & (hue > 95) & (hue < 160) & (c > 9) & (L[..., 0] > 6) & (L[..., 0] < 75); wall = free & ~sky & ~green & (v > .12) & (v < .62)
    return L, Y, c, sky, road, green, wall
def tex(l, m, s):
    d = ndi.gaussian_filter(l, s) - ndi.gaussian_filter(l, 2 * s); return float(np.std(d[m])) if m.sum() > 400 else None
def measure(rgb, car=False):
    L, Y, c, sky, road, green, wall = zones(rgb, car); l = L[..., 0]; o = {}; A = Y.size; st = lambda a, b: float(np.log2((a + 1e-4) / (b + 1e-4)))
    med = lambda a, m: float(np.median(a[m])) if m.sum() > 400 else None
    mid = float(np.median(Y)); o['contrast'] = st(np.percentile(Y, 95), np.percentile(Y, 10)); o['dark_share'] = 100 * float((l < 12).mean()); o['bright_share'] = 100 * float((l > 92).mean())
    o['colour'] = float(np.mean(c)); o['colour_bright'] = float(np.mean(c[l > np.percentile(l, 90)])); o['colour_dark'] = float(np.mean(c[l < np.percentile(l, 25)]))
    if road.mean() > .03:
        o['road_light'] = st(np.median(Y[road]), mid); o['road_warm'] = med(L[..., 2], road); o['road_green_red'] = med(L[..., 1], road)
        for s, n in ((1, 'fine'), (3, 'middle'), (9, 'coarse')): o['road_' + n] = tex(l, road, s)
        o['road_spread'] = float(np.percentile(l[road], 95) - np.percentile(l[road], 5))
    if sky.mean() > .03:
        o['sky_light'] = st(np.median(Y[sky]), mid); o['sky_blue'] = -med(L[..., 2], sky); r = np.where(sky.any(1))[0]; a, b = r[0], r[-1]
        q = [np.median(l[i][sky[i]]) for i in (a + (b - a) // 8, b - (b - a) // 8) if sky[i].sum() > 20]; o['sky_fade'] = float(q[-1] - q[0]) if len(q) == 2 else None
    if green.mean() > .01: o['green_colour'] = med(c, green); o['green_light'] = st(np.median(Y[green]), mid); o['green_fine'] = tex(l, green, 1); o['green_spread'] = float(np.percentile(l[green], 95) - np.percentile(l[green], 5))
    if wall.mean() > .08:
        for s, n in ((1, 'fine'), (4, 'middle'), (12, 'coarse')): o['wall_' + n] = tex(l, wall, s)
        o['wall_colour'] = med(c, wall); o['wall_dark'] = 100 * float((l[wall] < 20).mean()); g = ndi.uniform_filter(ndi.gaussian_gradient_magnitude(l, 1), 24); o['wall_empty'] = 100 * float((g[wall] < .9).mean())
    hot = (l > 85) & (Y > 4 * mid + .02); o['lamps_share'] = 100 * float(hot.mean()); halo = ndi.binary_dilation(hot, iterations=12) & ~ndi.binary_dilation(hot, iterations=3)
    if hot.sum() > 60: o['halo'] = st(np.median(Y[halo]), mid) if halo.sum() else None; o['halo_warm'] = med(L[..., 2], halo); o['halo_colour'] = med(c, halo)
    return {k: v for k, v in o.items() if v is not None and np.isfinite(v)}
KNOB = {'road_light': 'streets|asphalt albedo: {d} it', 'road_warm': 'streets|asphalt hue: {w}', 'road_green_red': 'streets|asphalt tint green to red', 'road_fine': 'streets|aggregate grain (1 px): {m}', 'road_middle': 'streets|patches, cracks, stains (3 px): {m}', 'road_coarse': 'streets|large wear, tyre tracks, repairs: {m}', 'road_spread': 'streets|spread of road brightness: {m}',
        'sky_light': 'light|sky against ground: {d} it', 'sky_blue': 'light|blue of the sky: {m}', 'sky_fade': 'light|brightening towards the horizon (haze): {m}', 'contrast': 'light|contrast bright to dark: {m}', 'dark_share': 'light|share of near black: {m}', 'bright_share': 'light|share of near white: {m}', 'colour': 'light|overall colour: {m}', 'colour_bright': 'light|colour in the bright parts: {m}', 'colour_dark': 'light|colour in the shadows: {m}',
        'green_colour': 'nature|leaf colour strength: {m}', 'green_light': 'nature|leaves: {d} them', 'green_fine': 'nature|fine leaf detail: {m}', 'green_spread': 'nature|light and shade inside crowns: {m}', 'wall_fine': 'facades|fine wall detail: {m}', 'wall_middle': 'facades|openings, ledges, signs: {m}', 'wall_coarse': 'facades|large contrast between fronts: {m}', 'wall_colour': 'facades|colour of fronts: {m}', 'wall_dark': 'facades|dark openings and shade: {m}', 'wall_empty': 'facades|walls without any detail: {m}',
        'lamps_share': 'light|area of burnt-out lamps and windows: {m}', 'halo': 'light|light around lamps: {m}', 'halo_warm': 'light|lamp colour: {w}', 'halo_colour': 'light|colour around lamps: {m}'}
def light_of(r):
    if r['time'] == 'night': return 'wet_night' if r['weather'] in ('rain', 'wet') else 'night'
    if r['time'] in ('dusk', 'dawn', 'sunset', 'sunrise'): return 'dusk'
    return 'overcast' if r['weather'] in ('overcast', 'storm', 'rain', 'haze') else 'day'
def build():
    S = {}
    for r in csv.DictReader(open(R / 'Runtime/recon/refs_manifest.csv', newline='', encoding='utf-8')):
        p = R / 'cache/refs/miami' / r['file']
        if r['place'] == 'miami' and p.exists() and r['chase'] in ('1', '2') : S.setdefault(light_of(r), []).append((r['file'], measure(J.load(str(p)))))
    f = R / 'cache/reference/frames.csv'
    if f.exists():
        for r in csv.DictReader(open(f, newline='')): S.setdefault(r['light'], []).append((r['sequence'], measure(J.load(str(R / r['file'])))))
    out = {}
    for k, v in S.items():
        d = {}
        for m in KNOB:
            g = {}
            for n, x in v:
                if m in x: g.setdefault(n, []).append(x[m])                     # one vote per sequence, however many frames
            a = np.array([np.median(q) for q in g.values()])
            if len(a) >= 4: c = float(np.median(a)); d[m] = [round(c, 3), round(max(1.4826 * float(np.median(abs(a - c))), .08 * abs(c), .15), 3), len(a)]
        out[k] = {'pictures': len({n for n, _ in v}), 'range': d}
    (H / 'real.json').write_text(json.dumps(out, indent=1)); print({k: (v['pictures'], len(v['range'])) for k, v in out.items()})
def check(pic, light, car=True):
    Q = json.loads((H / 'real.json').read_text())[light]['range']; x = measure(J.load(pic), car); rows = []
    for m, (c, s, n) in Q.items():
        if m not in x: rows.append({'what': m, 'gap': None, 'ours': None, 'real': c, 'track': KNOB[m].split('|')[0], 'change': 'zone not found in our picture'}); continue
        g = (x[m] - c) / s; t, w = KNOB[m].split('|'); rows.append({'what': m, 'gap': round(g, 1), 'ours': round(x[m], 2), 'real': c, 'spread': s, 'track': t, 'change': w.format(d='darken' if g > 0 else 'brighten', m='less' if g > 0 else 'more', w='cooler' if g > 0 else 'warmer')})
    return sorted(rows, key=lambda r: -abs(r['gap'] or 0))
if __name__ == '__main__':
    a = sys.argv[1:]
    if a[:1] == ['build']: build()
    else:
        r = check(a[1], a[a.index('--light') + 1], '--no-car' not in a); bad = [q for q in r if q['gap'] is not None and abs(q['gap']) > 1.5]
        print(f"{pathlib.Path(a[1]).name}: {len(bad)} of {len(r)} outside, mean gap {np.mean([min(6, abs(q['gap'])) for q in r if q['gap'] is not None]):.2f}")
        for q in bad[:14]: print(f"  {q['gap']:+6.1f}  {q['track']:8s} {q['change']}  (ours {q['ours']}, real {q['real']})")
        if '--json' in a: pathlib.Path(a[a.index('--json') + 1]).write_text(json.dumps(r, indent=1))
