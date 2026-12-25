"""Shared helpers for the scan library: paths, polite cached HTTP. Hosts are allow-listed; every host gets a minimum gap between requests."""
import hashlib, json, os, threading, time, urllib.parse, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
CACHE = os.path.join(ROOT, "cache", "scans")
RAW, OUT, META, INDEX = (os.path.join(CACHE, d) for d in ("raw", "out", "meta", "index"))
GAP = {"api.sketchfab.com": .25, "media.sketchfab.com": .05, "huggingface.co": .05, "api.polyhaven.com": .2, "dl.polyhaven.org": .05, "ambientcg.com": .5,
       "3d-api.si.edu": .3, "fuel.gazebosim.org": .3, "fuel.ignitionrobotics.org": .3, "cdn.polyhaven.com": .05, "acg-media.struffelproductions.com": .1,
       "acg-download.struffelproductions.com": .2, "threedscans.com": 1, "www.blenderkit.com": .5}
_last, _lock = {}, threading.Lock()


def get(url, timeout=180):
    u = urllib.parse.urlsplit(url)
    if u.scheme != "https" or u.hostname not in GAP:
        raise ValueError("host not on the list: " + url)
    for i in range(4):
        with _lock:
            t = max(time.time(), _last.get(u.hostname, 0) + GAP[u.hostname]); _last[u.hostname] = t
        time.sleep(max(0, t - time.time()))
        try:
            return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "asset-fetch/1.0"}), timeout=timeout).read()
        except urllib.error.HTTPError as e:
            if e.code in (400, 401, 403, 404) or i == 3: raise
            time.sleep(5 * (i + 1) if e.code != 429 else 30)
        except Exception:
            if i == 3: raise
            time.sleep(2 * (i + 1))


def inside(base, rel):
    p = os.path.realpath(os.path.join(base, rel))
    if not p.startswith(os.path.realpath(base) + os.sep): raise ValueError("path leaves the cache: " + rel)
    return p


def cached(url, path):
    """Download once; returns the local path."""
    if not os.path.exists(path):
        data = get(url); os.makedirs(os.path.dirname(path), exist_ok=True)
        open(path + ".part", "wb").write(data); os.replace(path + ".part", path)
    return path


def cached_json(url, name):
    return json.load(open(cached(url, os.path.join(META, name))))


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""): h.update(b)
    return h.hexdigest()
