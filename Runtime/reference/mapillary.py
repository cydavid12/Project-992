#!/usr/bin/env python3
"""Real street pictures along the set path from Mapillary (CC BY-SA 4.0, credit "Mapillary contributors"), for looking and measuring only.
  mapillary.py list    every 200 m of the path -> cache/reference/mly.json, chosen sequences -> mapillary.csv (numbers and links only)
  mapillary.py get [n] frames of the chosen sequences -> cache/reference/mly, added to cache/reference/frames.csv; 360 degree pictures are cut to our camera's view
The key is added by the network proxy (graph.mapillary.com); there is none in this code."""
import collections, concurrent.futures as F, csv, datetime, io, json, math, pathlib, sys
import collect as K
H, R, C = K.H, K.R, K.C; G = 'https://graph.mapillary.com/images?fields=id,captured_at,camera_type,sequence,compass_angle,width&limit=1000&bbox='
def points(place='miami', step=200):
    P = json.loads((R / f'Runtime/director/paths/{place}.json').read_text()); o = json.loads((R / f'Runtime/worldgen/districts/{place}.json').read_text())['origin']; L = P['line']; n = int(step / P['step_m'])
    for i in range(0, len(L) - 6, n):
        x, _, z = L[i]; x2, _, z2 = L[i + 5]; yield i * P['step_m'], o[0] - z / 111132, o[1] + x / (111320 * math.cos(math.radians(o[0]))), math.degrees(math.atan2(x2 - x, -(z2 - z))) % 360
def listing():
    def q(p): d = .0011; return p, (K.ask(f'{G}{p[2]-d:.5f},{p[1]-d:.5f},{p[2]+d:.5f},{p[1]+d:.5f}') or {}).get('data', [])
    A = {}; pts = list(points())
    with F.ThreadPoolExecutor(8) as ex:
        for p, v in ex.map(q, pts):
            for a in v:
                t = datetime.datetime.fromtimestamp(a['captured_at'] / 1000, datetime.timezone.utc).replace(tzinfo=None); turn = abs((a.get('compass_angle', 0) - p[3] + 180) % 360 - 180); ball = a.get('camera_type') in ('spherical', 'equirectangular')
                if ball or turn < 40: A.setdefault(a['id'], {'id': a['id'], 'seq': a['sequence'], 'ball': ball, 'yaw': (p[3] - a.get('compass_angle', 0)) % 360 if ball else 0, 'path_m': p[0], 'lat': p[1], 'lon': p[2], 't': t.isoformat()[:19], 'sun': round(K.sun(p[1], p[2], t), 1), 'width': a.get('width')})
    C.mkdir(parents=True, exist_ok=True); (C / 'mly.json').write_text(json.dumps(list(A.values()))); S = collections.defaultdict(list)
    for a in A.values(): S[a['seq']].append(a)
    rows = []
    for s, v in S.items():
        v.sort(key=lambda a: a['t'])
        if len(v) >= 5: m = v[len(v) // 2]; rows.append({'id': 'mly_' + s, 'frames': len(v), 'date_utc': m['t'], 'sun': m['sun'], 'path_from': min(a['path_m'] for a in v), 'path_to': max(a['path_m'] for a in v), 'panorama': int(m['ball']), 'source': f"https://www.mapillary.com/app/?pKey={m['id']}", 'licence': 'CC BY-SA 4.0, Mapillary contributors'})
    rows.sort(key=lambda r: r['id'])
    with open(H / 'mapillary.csv', 'w', newline='') as f: w = csv.DictWriter(f, list(rows[0])); w.writeheader(); w.writerows(rows)
    band = lambda s: 'night' if s < -5 else 'dusk or dawn' if s < 6 else 'low sun' if s < 15 else 'day'
    print(len(pts), 'points', len(A), 'pictures', len(rows), 'sequences', dict(collections.Counter(band(r['sun']) for r in rows)), 'path covered', len({a['path_m'] for a in A.values()}), 'of', len(pts))
def fetch(day=60, each=6):
    """All sequences with a low sun or at night, and day sequences spread evenly over the path; panoramas are cut to our view."""
    import numpy as np; from PIL import Image, ImageStat; sys.path.insert(0, str(R / 'Effects')); import photo_judge as J
    A = collections.defaultdict(list); [A['mly_' + a['seq']].append(a) for a in json.loads((C / 'mly.json').read_text())]; rows = list(csv.DictReader(open(H / 'mapillary.csv', newline='')))
    low = [r for r in rows if float(r['sun']) < 15]; days = sorted((r for r in rows if float(r['sun']) >= 15), key=lambda r: (r['panorama'], int(r['path_from']), r['id'])); days = days[::max(1, len(days) // day)][:day]
    jobs = [(r['id'], a) for r in low + days for a in sorted(A[r['id']], key=lambda a: a['t'])[::max(1, int(r['frames']) // each)][:each]]
    def one(j):
        s, a = j; f = C / 'mly' / s / (a['id'] + '.jpg')
        if not f.exists():
            u = (K.ask(f"https://graph.mapillary.com/{a['id']}?fields=thumb_2048_url", tries=3) or {}).get('thumb_2048_url'); b = u and K.ask(u, tries=3, raw=True)
            if not b: return None
            im = Image.open(io.BytesIO(b)).convert('RGB')
            if a['ball']: im = Image.fromarray(np.clip(J.view(np.asarray(im, np.float32), a['yaw'] + 180, pitch=-2., fov=58., size=(1280, 832)), 0, 255).astype(np.uint8))
            f.parent.mkdir(parents=True, exist_ok=True); im.save(f, quality=92)
        im = Image.open(f); st = ImageStat.Stat(im.crop((0, 0, im.width, im.height // 3))).mean; up = sum(st) / 3; sun = a['sun']
        return {'sequence': s, 'file': str(f.relative_to(R)), 'light': 'night' if up < 45 and sun < 0 else 'dusk' if sun < 9 else 'day' if st[2] - st[0] > 14 else 'overcast', 'width': im.width}
    with F.ThreadPoolExecutor(8) as ex: out = [o for o in ex.map(one, jobs) if o]
    f = C / 'frames.csv'; old = [r for r in csv.DictReader(open(f, newline=''))] if f.exists() else []; old = [r for r in old if not r['sequence'].startswith('mly_')]
    with open(f, 'w', newline='') as h: w = csv.DictWriter(h, ['sequence', 'file', 'light', 'width']); w.writeheader(); w.writerows(old + out)
    n = collections.defaultdict(set); [n[o['light']].add(o['sequence']) for o in old + out]; print(len(out), 'of', len(jobs), 'frames; sequences now', {k: len(v) for k, v in n.items()}, sum(map(len, n.values())))
if __name__ == '__main__': {'list': listing, 'get': fetch}[sys.argv[1]]()
