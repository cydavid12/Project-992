"""Long drives through each real place, cut into chapters.   python3 World/geo_tours.py tokyo   (writes chapters into geo_sources.json)
Each stop: (lat, lon, search radius, street name that must be there, title of the chapter that STARTS here or None, priority)."""
import json
import math
import os
import sys

import numpy as np

import geo_fetch as G
import geo_route as R

TOURS = {
    "amalfi": dict(osm="osm_campania", box=(14.42, 40.58, 14.76, 40.70), factor=0.85, stops=[
        (40.6705, 14.7280, 1500, "=SS163", "Vietri sul Mare, the ceramics town", 3), (40.6640, 14.7120, 500, "=SS163", "Vietri to Cetara cliffs", 3),
        (40.6480, 14.7010, 500, "=SS163", "Cetara, tuna-fishing harbour and tower", 2), (40.6370, 14.6930, 600, "=SS163", "Capo d'Orso", 1),
        (40.6480, 14.6420, 500, "=SS163", "Maiori sea front", 2), (40.6500, 14.6260, 400, "=SS163", "Minori and the climb to Castiglione", 2),
        (40.6340, 14.6090, 500, "=SS163", "Atrani: road on arches above the square", 1), (40.6335, 14.6010, 400, "=SS163", "Amalfi harbour", 1),
        (40.6250, 14.5800, 600, "=SS163", "Conca dei Marini", 2), (40.6150, 14.5560, 600, "=SS163", "Furore fjord bridge", 1),
        (40.6110, 14.5260, 600, "=SS163", "Praiano", 2), (40.6180, 14.5080, 600, "=SS163", "Cliffs to Arienzo", 2),
        (40.6249, 14.4990, 500, "=SS163", "Into Positano", 1), (40.6304, 14.4870, 500, "=SS163", "Through upper Positano", 1),
        (40.6268, 14.4791, 400, "=SS163", "Belvedere and the road west", 2), (40.6230, 14.4560, 300, "=SS163", None, 0)]),
    "tokyo": dict(osm="osm_tokyo", box=(139.67, 35.63, 139.82, 35.73), factor=0.6, stops=[
        (35.6920, 139.7077, 60, "靖国通り", "Kabukicho and the rail bridge", 1), (35.6942, 139.6928, 80, "青梅街道", "Nishi-Shinjuku towers", 1),
        (35.6885, 139.6935, 120, None, "Under the city hall to Koshu-kaido", 1), (35.6888, 139.7030, 100, "甲州街道", "Shinjuku station south side to Meiji-dori", 2),
        (35.6790, 139.7055, 200, "明治通り", "Meiji-dori to Harajuku", 2), (35.6686, 139.7058, 60, "明治通り", "Omotesando zelkova avenue", 1),
        (35.6650, 139.7125, 80, None, "Aoyama to Shibuya", 2), (35.6595, 139.7005, 80, None, "Shibuya scramble crossing", 1),
        (35.6590, 139.7060, 150, "六本木通り", "Roppongi-dori under the expressway", 2), (35.6628, 139.7315, 100, None, "Roppongi crossing to Tokyo Tower", 1),
        (35.6592, 139.7470, 150, None, "Tokyo Tower to Hibiya", 2), (35.6745, 139.7605, 150, None, "Hibiya to Ginza", 2),
        (35.6717, 139.7650, 80, None, "Ginza Chuo-dori", 1), (35.6840, 139.7745, 80, "中央通り", "Nihonbashi to Akihabara", 1),
        (35.7000, 139.7712, 80, "中央通り", "Akihabara to Ueno", 1), (35.7110, 139.7740, 150, None, "Ueno to Asakusa", 2),
        (35.7108, 139.7965, 100, None, "Kaminarimon and Sumida river view", 1), (35.6970, 139.7855, 200, None, "Asakusabashi to Jimbocho", 3),
        (35.6958, 139.7580, 100, "靖国通り", "Jimbocho book street to Yasukuni shrine", 2), (35.6930, 139.7410, 200, "靖国通り", "Ichigaya moat to Akebonobashi", 3),
        (35.6925, 139.7170, 150, "靖国通り", "Back into Shinjuku", 2), (35.6918, 139.7090, 80, "靖国通り", None, 0)]),
    "dubai": dict(osm="osm_uae", box=(55.10, 25.05, 55.36, 25.30), factor=0.8, stops=[
        (25.0830, 55.1500, 1500, "Sheikh Zayed Road (north)", "Marina towers to Mall of the Emirates", 2), (25.1200, 55.2020, 500, "Sheikh Zayed Road (north)", "Al Quoz to Safa", 3),
        (25.18247, 55.25182, 60, "Sheikh Zayed Road (north)", "Business Bay with the Burj Khalifa", 1), (25.1950, 55.2790, 300, "Sheikh Mohammed Bin Rashid", "Downtown boulevard round the Burj Khalifa", 1),
        (25.1920, 55.2700, 300, "Sheikh Mohammed Bin Rashid", "Back to Sheikh Zayed Road", 2), (25.2100, 55.2745, 200, "Sheikh Zayed Road (north)", "Financial centre and Museum of the Future", 1),
        (25.2290, 55.2880, 300, None, "Zabeel and Karama to the old town", 3), (25.2620, 55.2980, 300, None, "Al Fahidi and Bur Dubai", 2),
        (25.2640, 55.3080, 500, "Baniyas", "Deira creek front", 1), (25.2690, 55.2950, 600, None, "Shindagha crossing", 2),
        (25.2330, 55.2640, 300, "Jumeira", "Jumeira Street, villas and mosque", 2), (25.1950, 55.2330, 300, "Jumeira", "Jumeira beach road", 3),
        (25.1420, 55.1930, 300, "Jumeira", "Burj Al Arab", 1), (25.1130, 55.1400, 500, "Palm Jumeirah", "Palm Jumeirah to Atlantis", 1), (25.1270, 55.1220, 800, None, None, 0)]),
    "miami": dict(osm="osm_miami", box=(-80.27, 25.70, -80.10, 25.87), factor=0.75, stops=[
        (25.8440, -80.1205, 200, "Collins", "Collins Avenue, Mid-Beach hotels", 2), (25.8130, -80.1230, 200, "Collins", "Collins Avenue to South Beach", 2),
        (25.7864, -80.1296, 80, "Ocean Drive", "Ocean Drive", 1), (25.7751, -80.1321, 60, "Ocean Drive", "Fifth Street to the causeway", 2),
        (25.7705, -80.1480, 300, "MacArthur", "MacArthur Causeway to downtown", 1), (25.7820, -80.1888, 150, "Biscayne", "Biscayne Boulevard and the arena", 1),
        (25.7720, -80.1885, 200, None, "Brickell Avenue canyon", 1), (25.7490, -80.2050, 300, None, "Bayshore Drive to Coconut Grove", 2),
        (25.7280, -80.2420, 200, None, "Coconut Grove village", 2), (25.7655, -80.2300, 200, "8th Street", "Calle Ocho, Little Havana", 1),
        (25.7660, -80.2010, 200, None, "Under the expressway to Wynwood", 3), (25.7980, -80.1992, 120, "2nd Avenue", "Wynwood murals", 1),
        (25.8130, -80.1930, 200, None, "Design District to Julia Tuttle Causeway", 2), (25.8110, -80.1600, 1200, "Julia Tuttle", "Julia Tuttle Causeway over the bay", 1), (25.8135, -80.1290, 200, None, None, 0)]),
    "norway": dict(osm="osm_nordland", box=(12.90, 67.85, 13.70, 68.20), factor=0.85, stops=[
        (68.1030, 13.2990, 1500, "=E10", "Flakstad beach and church", 2), (68.0890, 13.2330, 800, "=E10", "Ramberg white sand", 1),
        (68.0790, 13.1900, 1500, "=E10", "Selfjord mouth to Molnarodden", 2), (68.0350, 13.1700, 2000, "=E10", "Under the cliffs to Hamnoy", 2),
        (67.9560, 13.1330, 600, "=E10", "Hamnoy bridges and Sakrisoy", 1), (67.9417, 13.1114, 100, "=E10", "Reine", 1), (67.9290, 13.0800, 600, "=E10", "Reine to Moskenes", 2),
        (67.9000, 13.0500, 800, "=E10", "Sorvagen to A, the end of the road", 2), (67.8800, 12.9850, 800, "=E10", None, 0)]),
    "iceland": dict(osm=None, box=(-20.06, 63.38, -18.70, 63.66), factor=0.95, stops=[
        (63.4400, -18.7600, 2500, "=1", "Black sand plain of Myrdalssandur", 2), (63.4183, -18.9750, 400, "=1", "Into Vik", 1), (63.4188, -19.0060, 400, "=1", "Over the Reynisfjall ridge", 1),
        (63.4470, -19.0800, 1500, "=1", "Dyrholaey valley", 2), (63.4900, -19.3400, 1500, "=1", "Below Solheimajokull", 2), (63.5250, -19.5000, 1000, "=1", "Skogafoss", 1),
        (63.5300, -19.6300, 1500, "=1", "Under Eyjafjallajokull", 1), (63.6060, -19.9900, 1500, "=1", None, 0)]),
    "swiss-alps": dict(osm="osm_bern", box=(8.18, 46.54, 8.40, 46.73), factor=0.65, stops=[
        (46.7030, 8.2320, 600, "=6", "Innertkirchen valley floor", 3), (46.6560, 8.2900, 600, "=6", "Guttannen village and gorge", 2), (46.6120, 8.3080, 800, "=6", "Handegg hairpins", 1),
        (46.5908, 8.3273, 80, "=6", "Raeterichsbodensee", 1), (46.5812, 8.3330, 100, "=6", "Summerloch tunnel and Grimsel hairpins", 1), (46.5710, 8.3370, 500, "=6", "Grimselsee and the pass", 1),
        (46.5615, 8.3370, 600, "=6", None, 0)]),
}


def compass(a, b):
    k = math.cos(math.radians(a[1]))
    d = math.degrees(math.atan2((b[0] - a[0]) * k, b[1] - a[1])) % 360
    return ["north", "north-east", "east", "south-east", "south", "south-west", "west", "north-west"][int((d + 22.5) // 45) % 8]


def plan(slug, verbose=True):
    t = TOURS[slug]
    net = R.Net(G.get(t["osm"]) if t["osm"] else "overture", t["box"])
    chain, marks = net.path([s[:4] for s in t["stops"]], t.get("uturn", False))
    cuts = [0] + marks
    sec = lambda e: sum(d / (net.way[w]["speed"] * t["factor"] / 3.6) for _, _, d, w in e)
    out = []
    for s, a, b in zip(t["stops"], cuts, cuts[1:]):
        leg = chain[a:b]
        n = max(1, math.ceil(sec(leg) / 300))                    # never longer than 5 minutes
        part, acc, k = [[]], 0.0, 1
        for e in leg:
            if acc > k * sec(leg) / n and k < n:
                part.append([]); k += 1
            part[-1].append(e); acc += sec([e])
        for i, q in enumerate(part):
            st = {}
            for _, _, d, w in q:
                x = net.way[w]
                nm = x["name"] or x["ref"]
                if nm:
                    st[nm] = st.get(nm, 0) + d
            L = sum(e[2] for e in q)
            nodes = [q[0][0]] + [e[1] for e in q]
            via, run = [], 0.0
            for j, e in enumerate(q[:-1]):                       # exact map nodes often enough to pin the route down
                run += e[2]
                if run > 250:
                    via.append(e[1]); run = 0.0
            ll = lambda n: [round(net.pos[n][1], 7), round(net.pos[n][0], 7)]
            out.append({"chapter": len(out) + 1, "title": s[4] + (f" ({i + 1} of {n})" if n > 1 else ""), "priority": s[5], "km": round(L / 1000, 2),
                        "minutes": round(sec(q) / 60, 1), "direction": compass(net.pos[nodes[0]], net.pos[nodes[-1]]),
                        "streets": [k for k, v in st.items() if v > 0.06 * L], "tunnel_m": round(sum(e[2] for e in q if net.way[e[3]]["tunnel"])),
                        "timed_rules": sorted({f"{k}={v}" for e in q for k, v in net.way[e[3]]["tags"].items() if k.split(":")[0] in ("access", "motor_vehicle", "motorcar", "vehicle", "oneway")}),
                        "start": ll(nodes[0]), "via": [ll(n) for n in via], "end": ll(nodes[-1])})
    if verbose:
        print(f"{slug}: {sum(c['km'] for c in out):.1f} km, {sum(c['minutes'] for c in out):.0f} min")
        for c in out:
            print(c["chapter"], c["title"], f"P{c['priority']}", c["km"], "km", c["minutes"], "min", c["direction"], c["streets"][:5], c["timed_rules"][:2])
    return out


if __name__ == "__main__":
    f = os.path.join(G.HERE, "geo_sources.json")
    for slug in sys.argv[1:]:
        ch = plan(slug)
        S = json.load(open(f))
        S.setdefault("tours", {})[slug] = {"average_speed_factor": TOURS[slug]["factor"], "chapters": ch}
        json.dump(S, open(f, "w"), indent=1, ensure_ascii=False)
