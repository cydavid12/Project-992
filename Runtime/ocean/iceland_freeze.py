"""Builds the Iceland copy without its old water for one frame and saves it as cache/ocean/iceland_<frame>.blend.
Tools/bl light Runtime/ocean/iceland_freeze.py -- TRACK FRAME [quality] [old]     'old' keeps the painted sea, for the comparison"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from iceland_scene import CACHE, PARTS
import bpy, scene
a = sys.argv[sys.argv.index("--") + 1:]; track, frame, quality = a[0], int(a[1]), a[2] if len(a) > 2 else "final"; old = "old" in a; scene._paths(); import stage
s = stage.Scene("loop", track, quality, PARTS + (["sea", "surf", "bursts"] if old else [])); s.frame(frame); print("BUILT", s.mark.log, [o.name for o in bpy.data.objects if "Land" in o.name or "Shore" in o.name][:12])
bpy.app.handlers.frame_change_pre.clear(); bpy.app.handlers.frame_change_post.clear(); p = os.path.join(CACHE, "iceland_%04d%s.blend" % (frame, "_old" if old else "")); bpy.ops.wm.save_as_mainfile(filepath=p, compress=False); print("SAVED", p, os.path.getsize(p) // 2**20, "MB")
