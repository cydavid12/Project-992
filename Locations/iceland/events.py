"""Rare events of the Iceland lap, added to the unchanged loop (Tools/SCENE_API.md, "Events"). Imported only when an event is asked for.
Reserved, nothing built: a fissure glow on the ridge mountains.FISSURE, a geyser at mountains.GEYSER, the rock giant (all from lib branches)."""
import json
import math
import os

import numpy as np

import layout as L

SPEC = {e["id"]: e for e in json.load(open(os.path.join(L.HERE, "render_events.json")))}
WHALES = dict(s=660.0, u=215.0, turn=.75)          # where the pair surfaces: station, metres right of the road, heading against the road's


class Events:
    def __init__(self, stage, ids):
        self.stage, self.ids, self.scenes, self.roots, self.info = stage, ids, [], [], {}
        for i in ids:
            getattr(self, "_" + i.replace("-", "_"))(SPEC[i])

    def _whales(self, e):
        import heroes
        st = self.stage; p = st.at(WHALES["s"], WHALES["u"])[0]; yaw = float(np.ravel(st.line.frame(np.array([WHALES["s"]]))["yaw"])[0])
        r = heroes.add_event("two_whales", st.col, anchor=dict(pos=(p[0], p[1], .25), heading=yaw + WHALES["turn"]), t0=0, fps=30, frame_start=e["f0"] + 5, seed=2)
        self.info["whales"] = r; self._haze(r["objects"])

    def _haze(self, obs):
        import sky_blender
        sky_blender.apply_haze([m for o in obs if getattr(o, "type", "") == "MESH" for m in o.data.materials if m])

    def movers(self):
        return []

    def set(self, f):
        for s in self.scenes:
            s.pose(f + 1)
