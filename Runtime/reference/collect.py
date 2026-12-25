#!/usr/bin/env python3
"""Real driving pictures of Miami: sequences from KartaView (CC BY-SA 4.0, credit "KartaView contributors"), for looking and measuring only.
  collect.py list      sweeps Greater Miami, writes sequences.csv (committed: numbers and links, no pictures)
  collect.py get       fetches the frames into cache/reference (never committed, never a texture)
Not used: YouTube (its terms allow watching, not downloading), Google Street View (no copies), archives without a stated licence."""
import base64, collections, concurrent.futures as F, csv, datetime, json, math, pathlib, sys, time, urllib.error, urllib.request
H = pathlib.Path(__file__).resolve().parent; R = H.parents[1]; C = R / 'cache/reference'; API = 'https://api.kartaview.org/2.0/photo/'
def ask(url, tries=5, raw=False):
    for k in range(tries):
        try:
            b = urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'project-992-reference/1.0'}), timeout=40).read(); return b if raw else json.loads(b)
        except (urllib.error.URLError, TimeoutError, ValueError, ConnectionError) as e:
            if isinstance(e, urllib.error.HTTPError) and e.code in (400, 401, 403, 404): print(e.code, url[:110], e.read()[:160], file=sys.stderr); return None
            time.sleep(2 * 2 ** k)
    return None
def sun(lat, lon, t):
    """Height of the sun in degrees, good to half a degree. t: UTC."""
    d = (t - datetime.datetime(2000, 1, 1, 12)).total_seconds() / 86400; g = math.radians(357.529 + .98560028 * d); q = 280.459 + .98564736 * d
    l = math.radians(q + 1.915 * math.sin(g) + .02 * math.sin(2 * g)); e = math.radians(23.439); dec = math.asin(math.sin(e) * math.sin(l)); ra = math.atan2(math.cos(e) * math.sin(l), math.cos(l))
    h = math.radians((18.697374558 + 24.06570982441908 * d) * 15 + lon) - ra; a = math.radians(lat); return math.degrees(math.asin(math.sin(a) * math.sin(dec) + math.cos(a) * math.cos(dec) * math.cos(h)))
def sweep():
    """All photos in Greater Miami, circle by circle (500 m is the service's largest)."""
    f = C / 'photos.json'
    if f.exists(): return json.loads(f.read_text())
    def q(p):
        out = []
        for page in range(1, 5):
            d = ask(API + f'?lat={p[0]:.4f}&lng={p[1]:.4f}&radius=500&itemsPerPage=150&page={page}'); x = ((d or {}).get('result') or {}).get('data') or []; out += x
            if len(x) < 150: break
        return out
    D = {}
    with F.ThreadPoolExecutor(8) as ex:
        for x in ex.map(q, [(25.70 + .0085 * i, -80.30 + .0094 * j) for i in range(24) for j in range(20)]):
            for a in x: D[a['id']] = {k: a.get(k) for k in ('sequenceId', 'sequenceIndex', 'shotDate', 'lat', 'lng', 'heading', 'width', 'height', 'fileurlLTh', 'projection', 'visibility')}
    C.mkdir(parents=True, exist_ok=True); f.write_text(json.dumps(D)); return D
def listing():
    G = collections.defaultdict(list)
    for a in sweep().values():
        if a['visibility'] == 'public' and a['projection'] == 'PLANE': G[a['sequenceId']].append(a)      # photos their owner hid stay hidden
    rows = []
    for s, v in G.items():
        if len(v) < 5: continue
        v.sort(key=lambda a: int(a['sequenceIndex'])); m = v[len(v) // 2]; la, lo = float(m['lat']), float(m['lng'])
        rows.append({'id': f'kv_{s}', 'frames': len(v), 'date_utc': m['shotDate'][:19], 'sun': round(sun(la, lo, datetime.datetime.fromisoformat(m['shotDate'][:19])), 1), 'lat': round(la, 5), 'lon': round(lo, 5), 'width': m['width'], 'height': m['height'],
                     'source': f'https://kartaview.org/details/{s}/{m["sequenceIndex"]}', 'licence': 'CC BY-SA 4.0, KartaView contributors', 'photos': ' '.join(a['fileurlLTh'].split('/files/')[-1] + '@' + a['fileurlLTh'].split('//')[1].split('.')[0] for a in v[::max(1, len(v) // 10)][:12])})
    rows.sort(key=lambda r: r['id'])
    with open(H / 'sequences.csv', 'w', newline='') as f: w = csv.DictWriter(f, list(rows[0])); w.writeheader(); w.writerows(rows)
    print(len(rows), 'public sequences of 5 frames or more; sun', sorted(collections.Counter('low' if r['sun'] < 12 else 'high' for r in rows).items()))
def fetch():
    """Frames into cache/reference/kv, and frames.csv with the light of each sequence (from the sun and from the picture itself)."""
    from PIL import Image, ImageStat
    rows = list(csv.DictReader(open(H / 'sequences.csv', newline=''))); jobs = [(r, p) for r in rows for p in r['photos'].split()]
    def one(j):
        r, p = j; q, host = p.split('@'); f = C / 'kv' / r['id'] / q.replace('/', '_').replace('.jpeg', '.jpg')
        if not f.exists():
            b = ask('https://cdn.kartaview.org/pr:sharp/' + base64.urlsafe_b64encode(f'https://{host}.openstreetcam.org/files/{q}'.encode()).decode().rstrip('='), tries=2, raw=True)      # the storage hosts themselves do not answer
            if not b: return r, None
            f.parent.mkdir(parents=True, exist_ok=True); f.write_bytes(b)
        return r, f
    out = []
    with F.ThreadPoolExecutor(6) as ex:
        for r, f in ex.map(one, jobs):
            if not f: continue
            try: im = Image.open(f).convert('RGB')
            except OSError: f.unlink(); continue
            st = ImageStat.Stat(im.crop((0, 0, im.width, im.height // 3))); up = sum(st.mean) / 3; blue = st.mean[2] - st.mean[0]; sun_ = float(r['sun'])
            out.append({'sequence': r['id'], 'file': str(f.relative_to(R)), 'light': 'night' if sun_ < -6 or up < 45 else 'dusk' if sun_ < 9 else 'day' if blue > 14 else 'overcast', 'width': im.width})
    with open(C / 'frames.csv', 'w', newline='') as f: w = csv.DictWriter(f, ['sequence', 'file', 'light', 'width']); w.writeheader(); w.writerows(out)
    n = collections.defaultdict(set); [n[o['light']].add(o['sequence']) for o in out]; print(len(out), 'of', len(jobs), 'frames;', {k: len(v) for k, v in n.items()})
if __name__ == '__main__': {'list': listing, 'get': fetch}[sys.argv[1]]()
