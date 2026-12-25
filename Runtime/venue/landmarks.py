#!/usr/bin/env python3
"""World/landmarks.py and the civic buildings of World/buildings*.py -> cache/venue/build/landmarks: one mesh per landmark at three levels (0 to 160 m, 600 m, beyond).
Frame (Godot axes): middle of the front at pavement level, street towards +Z; the bridge: road surface at mid-span, along Z.
UV metres along and up each face; UV2: kind of surface, own light; CUSTOM0 colour (root), roughness; COLOR.a metal."""
import json, math, os, random, sys
import bpyless
import numpy as np
import buildings as B, landmarks as LM, stores, stores_build as SB
import stores as ST
from buildings_mesh import Mesh
from buildings_parts import PARTS
from bpyless import OUT
from stores import C  # noqa: F401
import importlib.util
_s = importlib.util.spec_from_file_location("venue_stores", os.path.join(os.path.dirname(os.path.abspath(__file__)), "stores.py")); VS = importlib.util.module_from_spec(_s); _s.loader.exec_module(VS)

K = dict(plain=0, stone=1, brick=2, plaster=3, wood=4, pane=5, far=6, dome=8, screen=9, tiles=10)
# name: (kind, colour or tint/trim/accent, roughness, metal, nits)
M = dict(limestone=("stone", "tint", .8, 0, 0), granite_dark=("stone", "tint", .6, 0, 0), trim_stone=("plain", "trim", .75, 0, 0), concrete=("plain", (.32, .31, .29), .85, 0, 0), stucco=("plaster", "tint", .85, 0, 0), wall_tint=("plaster", "tint", .85, 0, 0),
         brick_brown=("brick", (.16, .085, .055), .85, 0, 0), brick_buff=("brick", (.38, .27, .16), .85, 0, 0), timber_red=("wood", (.28, .035, .025), .7, 0, 0), timber_dark=("wood", (.07, .045, .03), .7, 0, 0), frame_white=("plain", (.68, .67, .63), .5, 0, 0),
         frame_dark=("plain", (.035, .034, .033), .45, .2, 0), metal_dark=("plain", (.04, .04, .042), .45, .6, 0), metal_bronze=("plain", (.16, .10, .05), .42, .85, 0), metal_alu=("plain", (.62, .63, .64), .35, .9, 0), metal_galv=("plain", (.42, .43, .44), .45, .8, 0), metal_painted=("plain", "accent", .5, .2, 0),
         accent_paint=("plain", "accent", .5, 0, 0), accent_roof=("tiles", "accent", .6, 0, 0), accent_canvas=("plain", "accent", .9, 0, 0), canvas_white=("plain", (.7, .69, .65), .9, 0, 0), trim_paint=("plain", "trim", .5, 0, 0), shop_paint=("plain", "accent", .5, 0, 0), terracotta=("tiles", (.36, .13, .06), .8, 0, 0),
         roof_tile=("tiles", (.36, .14, .07), .8, 0, 0), slate=("tiles", (.06, .065, .075), .6, 0, 0), majolica=("dome", (1, 1, 1), .25, 0, 0), LM_dome=("dome", (1, 1, 1), .25, 0, 0), roof_felt=("plain", (.05, .05, .05), .9, 0, 0), gravel=("plain", (.2, .19, .17), .95, 0, 0), stain=("plain", (.09, .08, .07), .9, 0, 0),
         stock=("plain", (.25, .2, .15), .6, 0, 8), stock_print=("plain", (.4, .3, .25), .6, 0, 8), stock_shelf=("plain", (.3, .25, .2), .6, 0, 0), goods=("plain", (.3, .25, .2), .6, 0, 8), bulb=("plain", (1, .72, .4), .3, 0, 900), lamp_warm=("plain", (1, .68, .36), .3, 0, 700), lamp_red=("plain", (1, .03, .02), .3, 0, 600),
         lamp_dial=("plain", (1, .86, .62), .4, 0, 160), neon=("plain", (1, .25, .15), .3, 0, 900), lightbox=("plain", (.9, .88, .8), .4, 0, 200), sign_box=("plain", (.05, .05, .05), .4, 0, 0), sign_lit=("plain", (1, .8, .5), .4, 0, 350), print_lit=("plain", (.7, .65, .55), .4, 0, 120), print_out=("plain", (.6, .56, .5), .6, 0, 0),
         glass_dark=("plain", (.02, .025, .03), .06, 0, 0), glass_shop=("plain", (.03, .035, .04), .05, 0, 0), glass_rail=("plain", (.05, .07, .07), .05, 0, 0), tile_dark=("plain", (.05, .05, .055), .3, 0, 0), pane=("pane", (1, 1, 1), .06, 0, 0), pane_lobby=("pane", (1, 1, 1), .06, 0, 1), pane_shop=("pane", (1, 1, 1), .06, 0, 1), pane_back=("pane", (1, 1, 1), .06, 0, 0),
         far=("far", "tint", .5, 0, 0), far_wall=("far", "tint", .7, 0, 0), far_crown=("far", "tint", .6, 0, 0), ST_screen=("screen", (1, 1, 1), .2, 0, 900), precast_white=("plain", (.6, .59, .56), .7, 0, 0), brownstone=("stone", (.2, .1, .06), .8, 0, 0))
LIST = dict(stepped_tower=("new-york", {}), screen_tower_round=("new-york", dict(style="screen_tower", form="round")), screen_tower_stack=("new-york", dict(style="screen_tower", form="stack")), screen_tower_blade=("new-york", dict(style="screen_tower", form="blade")), theatre=("new-york", {}),
            dome_church=("amalfi", {}), amalfi_church=("amalfi", {}), quay_house=("norway", {}), gothic=("nocturne", {}), gothic_tower=("nocturne", {}), courthouse=("nocturne", {}), station=("nocturne", {}), clock_tower=("nocturne", {}), press_building=("nocturne", {}), super_tower=("dubai", {}))


def soup(m, paint, off=(0, 0, 0), yaw=0.0):
    q = {k: v for k, v in _corners(m, paint).items()}; c, s = math.cos(yaw), math.sin(yaw); R = np.array([[c, -s, 0], [s, c, 0], [0, 0, 1.0]])
    q["v"] = q["v"] @ R.T + np.asarray(off, float); q["n"] = q["n"] @ R.T; return q


def _corners(m, paint):
    v, loops, sizes, mi, names, at = m.arrays(); st = np.r_[0, np.cumsum(sizes)[:-1]]; A, F = [], []
    for k in range(1, int(sizes.max()) - 1):
        q = np.flatnonzero(sizes > k + 1); A.append(np.stack([loops[st[q]], loops[st[q] + k], loops[st[q] + k + 1]], 1)); F.append(q)
    T, F = np.concatenate(A), np.concatenate(F); a = np.cross(v[T[:, 1]] - v[T[:, 0]], v[T[:, 2]] - v[T[:, 0]]); ok = np.linalg.norm(a, axis=1) > 1e-8; T, F, a = T[ok], F[ok], a[ok]
    n = VS.corner_normals(v, T, .5); p = v[T]; mat = mi[F]; u = a / np.linalg.norm(a, axis=1, keepdims=True); flat = np.abs(u[:, 2]) > .75
    t = np.stack([-u[:, 1], u[:, 0], 0 * u[:, 0]], 1); t /= np.maximum(np.linalg.norm(t, axis=1, keepdims=True), 1e-6)
    uv = np.where(flat[:, None, None], p[..., :2], np.stack([np.einsum("tcj,tj->tc", p, t), p[..., 2]], -1)); tuv = at["tuv"][T] if "tuv" in at else None
    base, uv2, metal = np.zeros((len(T), 3, 4)), np.zeros((len(T), 3, 2)), np.zeros((len(T), 3))
    for i, nm in enumerate(names):
        s = mat == i; b = nm.split(":")[0]
        if ":" in nm: q = [float(x) for x in nm.split(":")[1].split(",")]; k, col, ro, me, em = "wood" if b.startswith("wood") else "brick" if b == "brick" else "plain", q[:3], q[3], q[4], q[5] * 90
        else: k, col, ro, me, em = M.get(b, ("plain", (.3, .3, .3), .7, 0, 0)); MISS.add(b) if b not in M else None
        base[s] = [*(paint[col] if isinstance(col, str) else col), ro]; metal[s] = me; uv2[s] = [K[k], em]
        if k in ("dome", "screen") and tuv is not None: uv[s] = tuv[s][..., :2]
    return dict(v=p, n=n, uv=uv, uv2=uv2, base=base, metal=metal)


MISS = set()


def save(path, L):
    q = {k: np.concatenate([a[k] for a in L]) for k in L[0]}; q["surf"] = np.zeros(len(q["v"]), int); q["tile"] = np.zeros(q["v"].shape[:2])
    return VS.save(path, q, [], 1.0, {})


def kit(name):
    place, p = LIST[name]; p = dict(p); style = p.pop("style", name); out = {}; random.seed(1)
    for lv, lod in enumerate((0, 2, 3)):
        k = B.Kit("live", seed=3); b = k.add(style, at=(0, 0, 0), lod=lod, **p); at = b.attrs(); paint = {c: tuple(at[c]) for c in ("tint", "trim", "accent")}; L = [soup(b.shell, paint)]
        for (nm, l, kw), rows in k._instances().items():
            if nm == "sign": continue                             # lettering is Blender text: not in the live world
            m = Mesh(); PARTS[nm](m, l, **dict(kw))
            if m.n: L += [soup(m, paint, r[0], r[1]) for r in rows]
        out[lv] = save(os.path.join(OUT, "build", "landmarks", f"{name}_{lv}"), L)
        if lv == 0: v = np.concatenate([x["v"].reshape(-1, 3) for x in L]); box = [v.min(0), v.max(0)]
    return name, dict(places=[place], width=round(b.width, 1), depth=round(b.depth, 1), height=round(b.height, 1), bounds=[np.round(x, 1).tolist() for x in box], triangles=list(out.values()))


def loose(name, fn, place, **kw):
    got = []; SB.to_mesh, keep = (lambda n, m, tex, *a, **k: got.append((n, m)) or bpyless.sys.modules["bpy"]), SB.to_mesh
    paint = dict(tint=(.25, .205, .155), trim=(.40, .36, .3), accent=(.3, .3, .3))
    try: fn(collection=None, **kw)
    finally: SB.to_mesh = keep
    L = [soup(m, paint) for n, m in got if m.n and "beads" not in n]; beads = [soup(m, paint) for n, m in got if m.n and "beads" in n]
    for q in beads: q["base"][:] = [1, .74, .42, .4]; q["uv2"][:] = [0, 900]
    n = save(os.path.join(OUT, "build", "landmarks", f"{name}_0"), L + beads); v = np.concatenate([x["v"].reshape(-1, 3) for x in L])
    return name, dict(places=[place], width=0, depth=0, height=round(float(v[:, 2].max()), 1), bounds=[np.round(v.min(0), 1).tolist(), np.round(v.max(0), 1).tolist()], triangles=[n])


if __name__ == "__main__":
    os.makedirs(os.path.join(OUT, "build", "landmarks"), exist_ok=True); res = dict(kit(n) for n in LIST)
    for a in (("suspension_bridge", LM.suspension_bridge, "new-york"), ("fish_racks", LM.fish_racks, "norway")):
        try: k, v = loose(*a); res[k] = v
        except Exception as e: print(a[0], "failed:", repr(e)[:200])
    json.dump(dict(schema="p992.landmarks/1", landmarks=res), open(os.path.join(OUT, "build", "landmarks", "catalogue.json"), "w"), indent=1)
    for n, v in res.items(): print(n, v["places"][0], v["height"], "m", v["triangles"])
    print("materials without an entry:", sorted(MISS))
