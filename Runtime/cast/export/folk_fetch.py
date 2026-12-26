#!/usr/bin/env python3
"""Microsoft Rocketbox avatars (MIT licence, github.com/microsoft/Microsoft-Rocketbox) -> cache/runtime/cast/folk/{npz,tex,coat}: python3 folk_fetch.py [--only=Name,...]
Takes only the files of folk_files.txt (41 people, 2 dogs, their motions), one person at a time, and deletes each download as soon as it is converted: 2.9 GB pass through, about 0.4 GB lie on the disk at most. Can be stopped and started again. Needs curl, Pillow, numpy and Blender (Tools/bl)."""
import os, shutil, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, "..", "..", "..")); sys.path[:0] = [HERE]
F = os.path.join(ROOT, "cache", "runtime", "cast", "folk"); RAW = os.path.join(F, "raw"); URL = "https://raw.githubusercontent.com/microsoft/Microsoft-Rocketbox/master/Assets/"
only = next((a[7:].split(",") for a in sys.argv if a.startswith("--only=")), None); LINES = [l.rstrip("\n") for l in open(os.path.join(HERE, "folk_files.txt")) if l.strip() and l[0] != "#"]


def get(path, to):
    os.makedirs(os.path.dirname(to), exist_ok=True)
    subprocess.run(["curl", "-sSfL", "--retry", "5", "--retry-delay", "2", "-C", "-", "-m", "600", "-o", to + ".part", URL + path.replace(" ", "%20")], check=True); os.replace(to + ".part", to)


def person(n):
    import folk_skin
    L = [l for l in LINES if f"/{n}/" in l]; pics = [l for l in L if l.endswith(".tga")]; have = os.path.exists(os.path.join(F, "npz", n + ".npz")); dog = "Animals/" in L[0]; done = os.path.join(F, "coat", n + ".png") if dog else os.path.join(F, "tex", n + "_n.png")
    if not have: [get(l, os.path.join(RAW, "fbx", os.path.basename(l))) for l in L if l.endswith(".fbx")]
    if not os.path.exists(done):
        d = os.path.join(RAW, "pic", n); [get(l, os.path.join(d, "Textures", os.path.basename(l))) for l in pics]
        if dog:
            from PIL import Image
            os.makedirs(os.path.dirname(done), exist_ok=True); Image.open(os.path.join(d, "Textures", os.path.basename(pics[0]))).convert("RGB").resize((1024, 1024), Image.LANCZOS).save(done)
        else: os.makedirs(os.path.join(F, "tex"), exist_ok=True); folk_skin.one((d, os.path.join(F, "tex")))
        shutil.rmtree(d)
    return n


if __name__ == "__main__":
    people = sorted({l.split("/")[1 if l.startswith("Animals") else 2] for l in LINES if not l.startswith("Animations")}); moves = [l for l in LINES if l.startswith("Animations")]
    if only: people = [p for p in people if p in only]
    with ThreadPoolExecutor(4) as ex:
        for i, n in enumerate(ex.map(person, people)): print(f"PERSON {n} {i + 1}/{len(people)}", flush=True)
        todo = [l for l in moves if not os.path.exists(os.path.join(F, "npz", os.path.basename(l).replace(".max.fbx", "") + ".npz"))]; list(ex.map(lambda l: get(l, os.path.join(RAW, "fbx", "Animations", os.path.basename(l))), todo)); print(f"MOTIONS {len(todo)} fetched, {len(moves)} in all", flush=True)
    if os.path.isdir(os.path.join(RAW, "fbx")):                          # three Blenders, a third of the files each
        k = 3; ps = [subprocess.Popen([os.path.join(ROOT, "Tools", "bl"), "light", os.path.join(HERE, "folk_read.py"), "--", os.path.join(RAW, "fbx"), os.path.join(F, "npz"), f"{i}/{k}"], stdout=open(os.path.join(F, f"read{i}.log"), "w"), stderr=subprocess.STDOUT) for i in range(k)]
        if any([p.wait() for p in ps]): sys.exit(f"Blender could not read the library, see {F}/read*.log")
    shutil.rmtree(RAW, ignore_errors=True); lost = [n for n in people + ([] if only else [os.path.basename(l).replace(".max.fbx", "") for l in moves]) if not os.path.exists(os.path.join(F, "npz", n + ".npz"))]
    if lost: sys.exit("missing: " + " ".join(lost))
    print("FOLK FETCHED")
