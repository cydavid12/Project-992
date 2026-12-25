"""Runs the steps of steps.json for one place: in parallel, each only when the content of its inputs changed. Start it with build.sh.

A step's key = its command, the content of its input files, and the content of what earlier steps gave it. If an earlier step runs again but gives the same files, later steps are skipped.
Stamps: cache/tech/<place>/<step>.json; logs beside them. A step counts as done only if its outputs exist, are not empty and are still the files it wrote.
"""
import argparse, concurrent.futures as cf, glob, hashlib, json, os, re, signal, subprocess, sys, threading, time

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE))
MEMO, LOCK, LIVE = {}, threading.Lock(), set()


def files(patterns, place):
    """Files behind the patterns, sorted; a folder means everything in it; '!text' drops paths that contain the text."""
    drop = [p[1:] for p in patterns if p[0] == "!"] + ["__pycache__", "/.godot/", ".uid", "/API.md"]; out = set()
    for p in patterns:
        if p[0] == "!": continue
        for q in glob.glob(os.path.join(ROOT, p.replace("{place}", place)), recursive=True):
            out.update([q] if os.path.isfile(q) else [os.path.join(d, f) for d, _, fs in os.walk(q) for f in fs])
    return sorted(f for f in out if os.path.isfile(f) and not any(x in f for x in drop))


def sha(path):
    """Content hash, remembered while size and time stay the same."""
    s = os.stat(path); k = os.path.relpath(path, ROOT); m = MEMO.get(k)
    if m and m[0] == s.st_size and m[1] == s.st_mtime_ns: return m[2]
    h = hashlib.file_digest(open(path, "rb"), "sha256").hexdigest()[:24]; MEMO[k] = [s.st_size, s.st_mtime_ns, h]; return h


def tree(patterns, place):
    h = hashlib.sha256(); n = b = 0
    for f in files(patterns, place):
        h.update(f"{os.path.relpath(f, ROOT)}\0{sha(f)}\n".encode()); n += 1; b += os.path.getsize(f)
    return h.hexdigest()[:24], n, b


class Pipeline:
    def __init__(self, place, steps, a):
        self.place, self.S, self.a, self.dir = place, steps, a, os.path.join(ROOT, "cache", "tech", place); self.out = {}; os.makedirs(self.dir, exist_ok=True)

    def cmd(self, n): return self.S[n]["run"].replace("{place}", self.place)

    def stamp(self, n):
        try: return json.load(open(f"{self.dir}/{n}.json"))
        except (OSError, ValueError): return {}

    def key(self, n):
        s = self.S[n]; h = hashlib.sha256(self.cmd(n).encode()); h.update(tree(s.get("inputs", []), self.place)[0].encode())
        for d in s.get("needs", []): h.update(self.out[d].encode())
        return h.hexdigest()[:24]

    def current(self, n, key):
        """Stored digest of the outputs if the step need not run, else the reason why it must."""
        st = self.stamp(n); s = self.S[n]
        if n in self.a.force: return None, "forced"
        if not st: return None, "never run here"
        if st["key"] != key: return None, "inputs changed"
        if s.get("outputs"):
            d, k, _ = tree(s["outputs"], self.place)
            if not k: return None, "outputs are gone"
            if d != st["out"]: return None, "outputs were changed from outside"
        return st["out"], "unchanged"

    def execute(self, n):
        s = self.S[n]; log = f"{self.dir}/{n}.log"; t = time.time(); limit = s.get("minutes", 60) * 60
        with open(log, "w") as f:
            f.write("$ " + self.cmd(n) + "\n"); f.flush(); p = subprocess.Popen(["bash", "-euo", "pipefail", "-c", self.cmd(n)], cwd=ROOT, stdout=f, stderr=subprocess.STDOUT, start_new_session=True); LIVE.add(p)
            try: rc = p.wait(limit)
            except subprocess.TimeoutExpired: os.killpg(p.pid, signal.SIGKILL); p.wait(); rc = f"stopped after {s.get('minutes', 60)} minutes"
            finally: LIVE.discard(p)
        text = open(log, errors="replace").read(); bad = re.search(s["fail_on"], text, re.M) if s.get("fail_on") else None
        if rc: raise RuntimeError(f"exit {rc}")
        if bad: raise RuntimeError(f"log says: {text[bad.start():].splitlines()[0][:200]}")
        d, k, b = tree(s.get("outputs", []), self.place)
        for o in s.get("outputs", []):
            if o[0] != "!" and not any(os.path.getsize(x) for x in files([o], self.place)): raise RuntimeError(f"it ended without an error but did not write {o.replace('{place}', self.place)}")
        return d, k, b, time.time() - t

    def one(self, n):
        with LOCK: key = self.key(n); d, why = self.current(n, key)
        if d: return d, f"{n:10s} unchanged"
        print(f"{n:10s} runs ({why})", flush=True); f = f"{self.dir}/{n}.json"
        if os.path.exists(f): os.remove(f)                                  # a stopped step never looks finished
        d, k, b, sec = self.execute(n)
        with LOCK: json.dump(dict(key=key, out=d, files=k, bytes=b, seconds=round(sec, 1), when=time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime())), open(f, "w"))
        return d, f"{n:10s} done in {sec:.0f} s" + (f", {k} files, {b / 1e6:.1f} MB" if k else "")

    def go(self, names):
        left, running, used, failed = list(names), {}, 0, {}; t = time.time()
        with cf.ThreadPoolExecutor(16) as ex:
            while left or running:
                for n in list(left):
                    needs = [d for d in self.S[n].get("needs", []) if d in names]; w = min(self.S[n].get("cores", 1), self.a.jobs)
                    if any(d in failed for d in needs): left.remove(n); failed[n] = "waits for " + next(d for d in needs if d in failed); continue
                    if all(d in self.out for d in needs) and used + w <= self.a.jobs:
                        for d in self.S[n].get("needs", []):                 # not part of this run (--only): take what is on disk
                            if d not in names: self.out[d] = self.stamp(d).get("out", "none")
                        left.remove(n); used += w; running[ex.submit(self.one, n)] = (n, w)
                if not running: continue
                for f in cf.wait(running, return_when=cf.FIRST_COMPLETED).done:
                    n, w = running.pop(f); used -= w
                    try: self.out[n], line = f.result(); print(line, flush=True)
                    except Exception as e:                                                       # other branches go on; everything that needs this one is left out
                        failed[n] = str(e); log = f"{self.dir}/{n}.log"; tail = open(log, errors="replace").read().splitlines()[-12:] if os.path.exists(log) else []
                        print(f"\n{n} FAILED: {e}\n  owner: {self.S[n]['owner']}   command: {self.cmd(n)}\n  log: {os.path.relpath(log, ROOT)}\n" + "\n".join("  | " + x[:220] for x in tail) + "\n", flush=True)
        print(f"{self.place}: {len(self.out)} of {len(names)} steps good, {time.time() - t:.0f} s")
        for n, e in failed.items(): print(f"  {'left out' if e.startswith('waits') else 'FAILED  '} {n}: {e}")
        return not failed


def main():
    p = argparse.ArgumentParser(); p.add_argument("place"); p.add_argument("--list", action="store_true"); p.add_argument("--jobs", type=int, default=os.cpu_count())
    for x in ("only", "force"): p.add_argument("--" + x, type=lambda v: v.split(","), default=[])
    p.add_argument("--until"); p.add_argument("--accept", metavar="REVIEWER"); a = p.parse_args(); S = json.load(open(f"{HERE}/steps.json"))["steps"]
    if a.accept: sys.exit(subprocess.call([sys.executable, f"{HERE}/compare.py", a.place, "--accept", a.accept]))
    unknown = [n for n in a.only + a.force + ([a.until] if a.until else []) if n not in S]
    if unknown: sys.exit(f"no such step: {', '.join(unknown)}; steps: {', '.join(S)}")
    names = [n for n in S if a.place in S[n].get("places", [a.place]) and (not a.only or n in a.only)]
    if a.until:
        keep = set(); todo = [a.until]
        while todo: n = todo.pop(); keep.add(n); todo += S[n].get("needs", [])
        names = [n for n in names if n in keep]
    P = Pipeline(a.place, S, a); m = os.path.join(ROOT, "cache", "tech", "hashes.json")
    if os.path.exists(m): MEMO.update(json.load(open(m)))
    if a.list:
        for n in names:
            st = P.stamp(n); print(f"{n:10s} {S[n]['owner']:9s} {str(st.get('seconds', '-')):>7s} s  {st.get('bytes', 0) / 1e6:8.1f} MB  {st.get('when', 'not done here'):22s} needs {' '.join(S[n].get('needs', [])) or '-'}")
        return
    def stop(*_):
        for q in list(LIVE): os.killpg(q.pid, signal.SIGKILL)
        os._exit(130)
    signal.signal(signal.SIGINT, stop); signal.signal(signal.SIGTERM, stop)
    try: ok = P.go(names)
    finally: json.dump(MEMO, open(m + ".new", "w")); os.replace(m + ".new", m)
    sys.exit(not ok)


if __name__ == "__main__": main()
