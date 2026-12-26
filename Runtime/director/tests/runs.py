"""Short summary of longrun.gd results with every fault.  python3 runs.py a.json b.json ..   (the table for a report: report.py)"""
import json, sys
T = {}
for f in sys.argv[1:]:
    d = json.load(open(f)); c = d["checks"]; print(f, "seed", d["args"].get("seed"), "traffic", d["args"].get("traffic", "default"), "| %.1f h, finished %s" % (d["simulated_hours"], d["finished"]), {k: round(v, 1) for k, v in c.items() if v and k not in ("seconds", "ticks", "speeding_s", "ego_max_jerk")})
    print("   at rest at red, nose to lane end", next((v for k, v in d.items() if k.startswith("rest_at_red")), "-"))
    for k in ("overlaps_ego", "red_ego", "ego_stood_4min", "ego_hard_brake", "held_off", "overlaps_npc", "pairs_near", "pairs_level", "popped_into_view", "seconds"): T[k] = T.get(k, 0) + c.get(k, 0)
    for n in d["notes"]:
        if n[0] not in ("pairs_near", "close_times", "cam_times"): print("  ", n[0], n[2], json.dumps(n[3])[:500])
print("together", T)
