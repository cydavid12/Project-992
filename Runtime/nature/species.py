"""Species table for the engine: python3 Runtime/nature/species.py -> cache/nature/built/species.json"""
import json, os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); C = f"{ROOT}/cache/nature"
IMP = "liveoak seagrape locust plane zelkova ginkgo birch lemon olive cypress stone_pine cedar_lebanon spruce larch maquis palm_coconut palm_royal palm_date palm_sabal bougainvillea opuntia birch_dwarf heath".split()       # kinds with a far picture
VIEW = {k: (320, 2) for k in IMP if k[:4] == "palm"} | {k: (256, 2) for k in "liveoak seagrape locust plane zelkova ginkgo lemon olive bougainvillea".split()}       # far pictures: pixels per view, heights (2: seen from the road, 0 and 23 degrees; else 128 pixels and 4 heights, for mountains)
if sys.argv[1:] == ["imp"]: print(*IMP); sys.exit()
def ramp(old, mid, new, **p): return dict(shader="leaf", p=dict(card=False, col_old="#" + old, col_mid="#" + mid, col_new="#" + new, **p))
TW = {"cypress": .15, "spruce": .15, "cedar": .15, "pine": .25, "larch": .4, "seagrape": .45, "liveoak": .35, "ficus": .3, "olive": .25, "maquis": .25, "bougain": .7}
ROUGH = {"ficus": .48, "lemon": .48, "liveoak": .52, "seagrape": .48, "bougain": .75}
M = {f"twig.{t}": dict(shader="leaf", t=dict(tex_a=f"twig_{t}_a", tex_n=f"twig_{t}_n"), p=dict(card=True, through=TW.get(t, .55), rough=ROUGH.get(t, .62))) for t in json.load(open(f"{C}/twigs/twigs.json"))}
M.update({f"twig.core_{t}": dict(shader="core", t=M[f"twig.{t}"]["t"], p=dict(card=True, cell_m=json.load(open(f"{C}/twigs/twigs.json"))[t]["m"] * 1.15, through=M[f"twig.{t}"]["p"]["through"] * .5, rough=M[f"twig.{t}"]["p"]["rough"])) for t in ("liveoak", "seagrape", "bougain") if f"twig.{t}" in M})
M.update({f"bark.{k}": dict(shader="bark", t=dict(tex_a=f"bark_{k}", tex_n=f"bark_{k}_n"), p=dict(tile=v, moss={"oak": .5, "spruce": .3}.get(k, 0.), ring={"palm_ring": .34, "palm_royal": .22}.get(k, 0.))) for k, v in json.load(open(f"{C}/tex/bark_scale.json")).items()})
plain = lambda c: dict(shader="bark", p=dict(plain=True, tint="#" + c))
M.update({"leaf.palm_coconut": ramp("77692f", "566a30", "7f9a45", dry=.14, rough=.42, through=.5), "leaf.palm_royal": ramp("5a5a2a", "4b6130", "64803f", dry=.08, rough=.45, through=.45), "leaf.palm_date": ramp("6a6c4c", "667052", "7d8a66", dry=.10, rough=.5, through=.3),
    "leaf.palm_fan": ramp("6e6436", "54683a", "718648", dry=.16, rough=.5, through=.4), "leaf.dead": ramp("5a3a20", "8c5a30", "b0793f", dry=.3, rough=.85, through=.25), "palm.dead": plain("85613a"), "palm.rachis": plain("8b8f4a"), "palm.shaft": plain("6f8a45"), "palm.stalk": plain("b98a3c"),
    "fruit.coconut": plain("8a8436"), "fruit.date": plain("8a4a1e"), "fruit.lemon": plain("d8b52a"), "fruit.fig": plain("a04a38"), "leaf.opuntia": plain("7a8a5a"), "core.dark": plain("20241a"), "pit.soil": dict(shader="bark", t=dict(tex_a="bark_pit", tex_n="bark_pit_n"), p=dict(tile=1.0)), "pit.rim": plain("a39d92"), "rock.scan": dict(shader="rock"),
    "leaf.g_lawn": ramp("7f8c48", "5f8034", "7fa34a", dry=.08, rough=.5, through=.6), "leaf.g_leaf": ramp("7a4a28", "a87a48", "c9a368", dry=.0, rough=.7, through=.4), "leaf.g_rough": ramp("a39460", "66783a", "7f954c", dry=.3, rough=.6, through=.5), "leaf.g_dune": ramp("b8a570", "8f9558", "8fa060", dry=.45, rough=.6, through=.4),
    "leaf.g_dry": ramp("b79c66", "c0a873", "a59a60", dry=.5, rough=.75, through=.4), "leaf.g_tussock": ramp("a8935c", "8b8a4c", "77854a", dry=.45, rough=.7, through=.45), "leaf.seed": ramp("b59a68", "c6ad7c", "cdb88a", dry=.2, rough=.8, through=.4)})
INFO = dict(_views={k: VIEW.get(k, (128, 4)) for k in IMP}, _materials=M, _ground=json.load(open(f"{C}/tex/ground.json"))); T = json.load(open(f"{C}/mesh/tris.json"))
if len(sys.argv) > 1 and sys.argv[1] == "check":       # every plant of plants.py with its 12 meshes and every texture the engine will ask for
    import plants; J = json.load(open(f"{C}/built/species.json")); B = f"{C}/built"; miss = [k for k in plants.BUILD if k not in J] + [f"{k}_{v}_{l}.res" for k in J if k[0] != "_" for v in range(4) for l in range(4 if J[k]["shade"] == 3 else 3) if not os.path.exists(f"{B}/mesh/{k}_{v}_{l}.res")]
    want = [t for m in J["_materials"].values() for t in m.get("t", {}).values()] + [f"ground_{g}_{q}" for g in J["_ground"] for q in "an"] + ["litter_leaves", "litter_leaves2"] + [f"imp_{k}_{v}_{q}" for k in IMP for v in range(4) for q in "ans"]; miss += [t + ".res" for t in want if not os.path.exists(f"{B}/tex/{t}.res")] + [f"{k}: no impostor entry" for k in IMP if "imp" not in J.get(k, {})]
    print("missing: " + ", ".join(miss[:30]) if miss else f"complete: {sum(k[0] != "_" for k in J)} species"); sys.exit(bool(miss))
def size(sp, v):
    f = open(f"{C}/mesh/{sp}_{v}_0.bin", "rb"); H = json.loads(f.read(int.from_bytes(f.read(4), "little"))); return H, [round(H["hi"][1], 2), round(max(H["hi"][0] - H["lo"][0], H["hi"][2] - H["lo"][2]), 2)]
for sp, tris in T.items():
    H, _ = size(sp, 0); h = H["hi"][1]
    # lod: far limits of the three meshes in metres at detail 1; then the far picture takes over. least: that hand-over is never nearer than this, whatever the preset, so that a picture of 256 to 320 pixels is not stretched
    k = max(.35, (h / 10) ** .7); lod = [round(16 * k), round(40 * k), round((95 if sp in VIEW else 190) * k), 0]; least = round(133 * k) if sp in VIEW else 0
    if sp.startswith("g_"): lod = [7, 18, 45, 0]
    if sp == "rock": lod = [16, 45, 150, 0]
    if sp == "tree_pit": lod = [30, 60, 110, 0]
    if sp == "hedge": lod = [14, 40, 200, 0]
    if sp == "opuntia": lod = [5, 12, 40, 0]
    if sp.startswith("palm"): lod, least = [12 if sp != "palm_date" else 9, 30, 72, 0], 100
    INFO[sp] = dict(height=round(h, 2), radius=round(max(H["hi"][0], -H["lo"][0], H["hi"][2], -H["lo"][2]), 2), tris=[tris[i:i + 3] for i in range(0, 12, 3)], lod=lod, least=least, shade=3 if os.path.exists(f"{C}/mesh/{sp}_0_3.bin") else 2, var=[size(sp, v)[1] for v in range(4)])          # var: height and crown width of each variant
p = f"{C}/imp/imp.json"
if os.path.exists(p):
    for k, v in json.load(open(p)).items(): INFO.get(k, {})["imp"] = v
os.makedirs(f"{C}/built", exist_ok=True); json.dump(INFO, open(f"{C}/built/species.json", "w"), indent=0); print(len(INFO) - 3, "species")
