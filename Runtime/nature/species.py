"""Species table for the engine: python3 Runtime/nature/species.py -> cache/nature/built/species.json"""
import json, os
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); C = f"{ROOT}/cache/nature"
def ramp(old, mid, new, **p): return dict(shader="leaf", p=dict(card=False, col_old="#" + old, col_mid="#" + mid, col_new="#" + new, **p))
TW = {"cypress": .15, "spruce": .15, "cedar": .15, "pine": .25, "larch": .4, "seagrape": .45, "liveoak": .35, "ficus": .3, "olive": .25, "maquis": .25, "bougain": .7}
ROUGH = {"ficus": .48, "lemon": .48, "liveoak": .52, "seagrape": .48, "bougain": .75}
M = {f"twig.{t}": dict(shader="leaf", t=dict(tex_a=f"twig_{t}_a", tex_n=f"twig_{t}_n"), p=dict(card=True, through=TW.get(t, .55), rough=ROUGH.get(t, .62))) for t in json.load(open(f"{C}/twigs/twigs.json"))}
M.update({f"bark.{k}": dict(shader="bark", t=dict(tex_a=f"bark_{k}", tex_n=f"bark_{k}_n"), p=dict(tile=v, moss={"oak": .5, "spruce": .3}.get(k, 0.), ring={"palm_ring": .14, "palm_royal": .16}.get(k, 0.))) for k, v in json.load(open(f"{C}/tex/bark_scale.json")).items()})
plain = lambda c: dict(shader="bark", p=dict(plain=True, tint="#" + c))
M.update({"leaf.palm_coconut": ramp("8c8240", "5d6f36", "7c9148", dry=.10, rough=.42, through=.5), "leaf.palm_royal": ramp("55622f", "4b6130", "64803f", dry=.08, rough=.45, through=.45), "leaf.palm_date": ramp("6a6c4c", "667052", "7d8a66", dry=.10, rough=.5, through=.3),
    "leaf.palm_fan": ramp("6c6a3c", "57693a", "718648", dry=.16, rough=.5, through=.4), "leaf.dead": ramp("6b5138", "8a6c4a", "a58a62", dry=.3, rough=.85, through=.25), "palm.dead": plain("8d7450"), "palm.rachis": plain("8b8f4a"), "palm.shaft": plain("6f8a45"), "palm.stalk": plain("b98a3c"),
    "fruit.coconut": plain("8a8436"), "fruit.date": plain("8a4a1e"), "fruit.lemon": plain("d8b52a"), "fruit.fig": plain("a04a38"), "leaf.opuntia": plain("7a8a5a"), "core.dark": plain("20241a"), "pit.soil": dict(shader="bark", t=dict(tex_a="bark_pit", tex_n="bark_pit_n"), p=dict(tile=1.0)), "pit.rim": plain("a39d92"), "rock.scan": dict(shader="rock"),
    "leaf.g_lawn": ramp("7f8c48", "5f8034", "7fa34a", dry=.08, rough=.5, through=.6), "leaf.g_leaf": ramp("7a4a28", "a87a48", "c9a368", dry=.0, rough=.7, through=.4), "leaf.g_rough": ramp("a39460", "66783a", "7f954c", dry=.3, rough=.6, through=.5), "leaf.g_dune": ramp("b8a570", "8f9558", "8fa060", dry=.45, rough=.6, through=.4),
    "leaf.g_dry": ramp("b79c66", "c0a873", "a59a60", dry=.5, rough=.75, through=.4), "leaf.g_tussock": ramp("a8935c", "8b8a4c", "77854a", dry=.45, rough=.7, through=.45), "leaf.seed": ramp("b59a68", "c6ad7c", "cdb88a", dry=.2, rough=.8, through=.4)})
INFO = dict(_materials=M, _ground=json.load(open(f"{C}/tex/ground.json"))); T = json.load(open(f"{C}/mesh/tris.json"))
for sp, tris in T.items():
    import numpy as np
    f = open(f"{C}/mesh/{sp}_0_0.bin", "rb"); n = int(np.frombuffer(f.read(4), "<i4")[0]); H = json.loads(f.read(n)); h = H["hi"][1]
    k = max(.35, (h / 10) ** .7); lod = [round(30 * k), round(75 * k), round(190 * k), 0 if h > 3 else round(380 * k)]
    if sp.startswith("g_"): lod = [7, 18, 45, 0]
    if sp == "rock": lod = [16, 45, 150, 0]
    if sp == "tree_pit": lod = [30, 60, 110, 0]
    if sp == "hedge": lod = [14, 40, 160, 0]
    if sp.startswith("palm"): lod = [27 if sp != "palm_date" else 18, 75, 210, 0]
    INFO[sp] = dict(height=round(h, 2), radius=round(max(H["hi"][0], -H["lo"][0], H["hi"][2], -H["lo"][2]), 2), tris=[tris[i:i + 3] for i in range(0, 12, 3)], lod=lod)
p = f"{C}/imp/imp.json"
if os.path.exists(p):
    for k, v in json.load(open(p)).items(): INFO.get(k, {})["imp"] = v
json.dump(INFO, open(f"{C}/built/species.json", "w"), indent=0); print(len(INFO) - 2, "species")
