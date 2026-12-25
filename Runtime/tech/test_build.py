"""Proof of the runner on a tiny made-up pipeline: python3 Runtime/tech/test_build.py (5 s)"""
import argparse, contextlib, io, os, shutil, sys, tempfile, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import build as B

B.ROOT = tempfile.mkdtemp(); R = B.ROOT; w = lambda p, t: open(f"{R}/{p}", "w").write(t); w("src", "one\n# note"); w("other", "x")
S = {"a": dict(owner="t", run="grep -v '#' src > a.out; echo a >> ran", inputs=["src"], outputs=["a.out"]),
     "b": dict(owner="t", run="cat a.out other > b.out; echo b >> ran", inputs=["other"], needs=["a"], outputs=["b.out"]),
     "p": dict(owner="t", run="sleep .6; echo 1 > p.out; echo p >> ran", outputs=["p.out"]), "q": dict(owner="t", run="sleep .6; echo 1 > q.out; echo q >> ran", outputs=["q.out"])}


def go(names="abpq", S=S, **k):
    w("ran", ""); B.MEMO.clear(); a = argparse.Namespace(force=[], jobs=4, **{}); a.__dict__.update(k); o = io.StringIO()
    with contextlib.redirect_stdout(o): ok = B.Pipeline("x", S, a).go(list(names))
    return ok, "".join(sorted(open(f"{R}/ran").read().split())), o.getvalue()


bad = 0
def check(text, good):
    global bad; bad += not good; print("ok   " if good else "WRONG", text)


t = time.time(); r = go(); check("first run does everything, independent steps side by side", r[:2] == (True, "abpq") and time.time() - t < 1.15)
check("second run does nothing", go()[:2] == (True, ""))
os.utime(f"{R}/src", (1, 1)); check("a new file time alone (fresh clone) does nothing", go()[1] == "")
w("src", "one\n# other note"); check("a change that gives the same result stops there", go()[1] == "a")
w("src", "two"); check("a real change runs what depends on it, nothing else", go()[1] == "ab" and open(f"{R}/b.out").read() == "two\nx")
os.remove(f"{R}/b.out"); check("a deleted output is made again", go()[1] == "b")
w("a.out", "damaged"); check("an output changed from outside is made again", go()[1] == "a" and open(f"{R}/a.out").read() == "two\n")
F = {**S, "a": {**S["a"], "run": "echo broken pipe; exit 3"}}; r = go(S=F); check("a failure names step, owner and log, skips what needs it, others go on", not r[0] and "a FAILED: exit 3" in r[2] and "| broken pipe" in r[2] and "left out b" in r[2] and "2 of 4" in r[2])
check("a failed step is not taken as done", go()[1] == "a")
F = {**S, "q": {**S["q"], "run": "true"}}; os.remove(f"{R}/q.out"); r = go("q", F); check("ending well without writing the output is a failure", not r[0] and "did not write q.out" in r[2])
F = {**S, "p": {**S["p"], "run": "echo SCRIPT ERROR here", "fail_on": "SCRIPT ERROR"}}; check("an error line in the log is a failure", not go("p", F)[0])
F = {**S, "p": {**S["p"], "run": "sleep 9", "minutes": .01}}; t = time.time(); check("a hanging step is stopped", not go("p", F)[0] and time.time() - t < 4)
J = __import__("json").load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "steps.json")))["steps"]; B.ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
dead = [(n, p) for n, s in J.items() for p in s.get("inputs", []) if p[0] != "!" and "{place}" not in p and not p.endswith("steps.json") and not B.files([p] + [q for q in s["inputs"] if q[0] == "!"], "miami")]
check(f"every input in steps.json names real files {dead or ''}", not dead); check("steps only need earlier steps", all(d in list(J)[:i] for i, s in enumerate(J.values()) for d in s.get("needs", [])))
shutil.rmtree(R); print("RUNNER", "PASSED" if not bad else f"FAILED ({bad})"); sys.exit(bool(bad))
