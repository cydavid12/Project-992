"""Raw arrays between the exporters and godot/bake.gd: b"P9CA", header length, JSON {meta, arrays: {name: [type, byte offset, count of numbers]}}, data."""
import json, os, struct
import numpy as np

KIND = {"float32": "f4", "float16": "f2", "int32": "i4", "uint8": "u1"}


def save(path, meta, arrays):
    b, idx = bytearray(), {}
    for n, a in arrays.items():
        a = np.ascontiguousarray(a); idx[n] = [KIND[a.dtype.name], len(b), int(a.size)]; b += a.tobytes(); b += bytes(-len(b) % 16)
    h = json.dumps(dict(meta=meta, arrays=idx)).encode(); h += b" " * (-(len(h) + 8) % 16); os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + ".tmp", "wb") as f:
        f.write(b"P9CA" + struct.pack("<I", len(h)) + h + bytes(b))
    os.replace(path + ".tmp", path)


def load(path):
    d = open(path, "rb").read(); n = struct.unpack("<I", d[4:8])[0]; h = json.loads(d[8:8 + n]); T = dict(f4="f4", f2="f2", i4="i4", u1="u1")
    return h["meta"], {k: np.frombuffer(d, T[t], c, 8 + n + o) for k, (t, o, c) in h["arrays"].items()}
