#!/usr/bin/env python3
"""Task status, or a symbol index: status.py [--index [word]]"""
import ast, json, os, re, sys
os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
SKIP = {".git", "cache", "__pycache__", ".build", "research"}


def files():
    for d, ds, fs in os.walk("."):
        ds[:] = [x for x in ds if x not in SKIP]
        yield from (os.path.join(d, f)[2:] for f in fs)


if "--index" in sys.argv:
    word = (sys.argv[sys.argv.index("--index") + 1:] or [""])[0].lower()
    for p in sorted(files()):
        out = []
        if p.endswith(".py"):
            for n in ast.parse(open(p).read()).body:
                if isinstance(n, (ast.FunctionDef, ast.ClassDef)):
                    a = ", ".join(x.arg for x in n.args.args) if isinstance(n, ast.FunctionDef) else "class"
                    out.append(f"{p}:{n.lineno} {n.name}({a})")
        elif p.endswith(".swift"):
            for i, l in enumerate(open(p), 1):
                m = re.match(r"\s*public\s+(?:final\s+|static\s+|mutating\s+)*(struct|class|enum|protocol|func|actor)\s+(\w+)", l)
                if m: out.append(f"{p}:{i} {m[1]} {m[2]}")
        for o in out:
            if word in o.lower(): print(o)
    sys.exit()
T = json.load(open("Shared/tasks.json"))["tasks"]
done = {t["id"] for t in T if t["status"] == "done"}
for t in T:
    wait = [d for d in t["deps"] if d not in done]
    print(f'{t["id"]} {t["status"]:<8} P{t["priority"]} {t["objective"][:52]:<52} {"waits " + ",".join(wait) if wait else "ready"}')
print({s: sum(t["status"] == s for t in T) for s in sorted({t["status"] for t in T})})
