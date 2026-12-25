#!/usr/bin/env python3
"""Fixed cameras for one front (for worldgen's view.gd): drive = from the lane at driving distance, across = from the park side, foot = ground floor, night.
  python3 Runtime/facades/shots.py miami <id-prefix> > shots.json"""
import glob, json, math, os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
f = glob.glob(os.path.join(ROOT, "cache/facades", sys.argv[1], sys.argv[2] + "*.json"))[0]; b = json.load(open(f)); o = b["origin"]; y = b["yaw"]; W = b["width"]; H = b["height"]
def P(s, h, d): return [o[0] + math.cos(y) * s + math.sin(y) * d, -o[2] + math.sin(y) * s - math.cos(y) * d, o[1] + h]     # x east, y north, z up
day = sys.argv[3] if len(sys.argv) > 3 else "2026-03-21T10:30"
L = [
    {"name": "drive", "eye": P(-22, 2.3, 13.5), "at": P(W * 0.45, H * 0.42, 0), "time": day, "fov": 58},
    {"name": "drive_s", "eye": P(W + 24, 2.3, 13.5), "at": P(W * 0.55, H * 0.42, 0), "time": day, "fov": 58},
    {"name": "across", "eye": P(W / 2 + 3, 1.7, 30), "at": P(W / 2, H * 0.5, 0), "time": day, "fov": 50},
    {"name": "foot", "eye": P(W * 0.2, 1.7, 12.5), "at": P(W * 0.62, 1.9, 2), "time": day, "fov": 55},
    {"name": "night", "eye": P(-20, 2.3, 13.5), "at": P(W * 0.45, H * 0.42, 0), "time": "2026-03-21T21:30", "fov": 58},
    {"name": "night_across", "eye": P(W / 2 + 3, 1.7, 30), "at": P(W / 2, H * 0.5, 0), "time": "2026-03-21T21:30", "fov": 50}]
k = os.environ.get("SHOTS", "").split()
print(json.dumps([s for s in L if not k or s["name"] in k]))
