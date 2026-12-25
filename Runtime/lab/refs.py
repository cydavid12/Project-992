"""Real photographs per place type, cut from CC0 Poly Haven panoramas (they are photographs) with the lab's camera. python3 Runtime/lab/refs.py [set ...] -> cache/photoref/lab/<set>/ (never committed)"""
import concurrent.futures as cf, hashlib, json, os, sys
import numpy as np
from PIL import Image
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); sys.path[:0] = [ROOT + "/Effects", ROOT + "/Tools"]
import photo_judge as J
OUT = ROOT + "/cache/photoref/lab"
SETS = json.load(open(HERE + "/refs.json"))


def one(job):
    import cv2; from fetch_polyhaven import get, HOSTS
    st, i, yaws = job; o = f"{OUT}/{st}"; os.makedirs(o, exist_ok=True)
    if all(os.path.exists(f"{o}/{i}__{y}.png") for y in yaws): return i, 0
    F = json.loads(get(HOSTS[0] + "files/" + i))["hdri"]; f = (F.get("8k") or F["4k"])["hdr"]; b = get(f["url"])
    if hashlib.md5(b).hexdigest() != f["md5"]: raise ValueError("md5 " + i)
    a = cv2.imdecode(np.frombuffer(b, np.uint8), cv2.IMREAD_UNCHANGED)[..., ::-1].astype(np.float32)
    for y in yaws: Image.fromarray((J.develop(J.view(a, y, size=(1280, 720)).astype(np.float32)) * 255 + .5).astype(np.uint8)).save(f"{o}/{i}__{y}.png")
    return i, len(b) / 1e6


if __name__ == "__main__":
    jobs = [(s, i, y) for s, d in SETS.items() if not sys.argv[1:] or s in sys.argv[1:] for i, y in d.items()]
    with cf.ProcessPoolExecutor(4) as ex:
        for j, f in [(j, ex.submit(one, j)) for j in jobs]:
            try: print(j[0], *f.result(), flush=True)
            except Exception as e: print("FAILED", j, repr(e)[:150], flush=True)
