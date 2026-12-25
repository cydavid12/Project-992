"""python3 pair.py out.png width a.png b.png ... : pictures side by side, two per row"""
import sys, os
from PIL import Image
W = int(sys.argv[2]); a = [Image.open(f).convert("RGB") for f in sys.argv[3:] if os.path.exists(f)]; a = [x.resize((W, x.height * W // x.width)) for x in a]; H = max(x.height for x in a)
w = Image.new("RGB", (W * min(2, len(a)), H * ((len(a) + 1) // 2)))
for i, x in enumerate(a): w.paste(x, (W * (i % 2), H * (i // 2)))
w.save(sys.argv[1])
