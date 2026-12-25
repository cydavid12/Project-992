"""Puts the parts written by dump.py together: python3 join.py DIR -> DIR/raw.npz, DIR/raw.json"""
import glob, json, os, sys
import numpy as np


def main(d):
    files = sorted(glob.glob(os.path.join(d, "raw_*.json"))); rig, mats, objs, lights, data = {}, {}, [], [], {}
    for f in files:
        J = json.load(open(f)); Z = np.load(f[:-5] + ".npz")
        for k, v in J["rig"].items():
            assert k not in rig or np.allclose(rig[k]["world"], v["world"], atol=1e-5), k
            rig[k] = v
        remap = np.array([mats.setdefault(m["name"], (len(mats), m))[0] for m in J["materials"]] or [0], np.int32); o0 = len(objs)
        objs += J["objects"]; lights += J["lights"]
        for n in {k.split("|")[0] for k in Z.files}:
            c = data.setdefault(n, dict(V=[], T=[], N=[], M=[], O=[])); b = sum(len(x) for x in c["V"])
            c["V"].append(Z[n + "|V"]); c["T"].append(Z[n + "|T"] + b); c["N"].append(Z[n + "|N"]); c["M"].append(remap[Z[n + "|M"]]); c["O"].append(Z[n + "|O"] + o0)
    np.savez(os.path.join(d, "raw.npz"), **{n + "|" + k: np.concatenate(x) for n, c in data.items() for k, x in c.items()})
    json.dump(dict(rig=rig, materials=[m for _, m in sorted(mats.values(), key=lambda q: q[0])], objects=objs, lights=lights), open(os.path.join(d, "raw.json"), "w"), indent=1)
    print("JOIN", len(files), "parts,", len(objs), "objects,", sum(o["tris"] for o in objs), "triangles,", len(mats), "materials,", len(rig), "nodes")


if __name__ == "__main__":
    main(sys.argv[1])
