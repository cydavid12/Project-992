"""Pictures for the Times Square screens: the original adverts of Runtime/data/new-york/ny_ads.py (invented names) in one sheet of 8 x 4 square cells -> <out>/screens_a.png.
    python3 Runtime/places/new-york/screens.py <out folder>        (order of the cells: style.ADS)"""
import os
import subprocess
import sys

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
sys.path[:0] = [os.path.join(ROOT, "Runtime", "worldgen"), HERE]
import style                                                               # noqa: E402

N = 512
if not os.path.exists(os.path.join(ROOT, "cache", "new-york", "font", "Bungee.ttf")):
    subprocess.run([sys.executable, os.path.join(ROOT, "Locations", "new-york", "fetch_assets.py")], check=True)
if not os.path.exists(os.path.join(ROOT, "cache", "stores", "font", "BebasNeue-Regular.ttf")):
    subprocess.run([sys.executable, os.path.join(ROOT, "World", "stores_tex.py")], check=True)
subprocess.run([sys.executable, os.path.join(ROOT, "Runtime", "data", "new-york", "ny_ads.py")], check=True)
S = Image.new("RGB", (8 * N, 4 * N))
for k, n in enumerate(style.ADS):
    S.paste(Image.open(os.path.join(ROOT, "cache", "new-york", "ads", n + ".jpg")).convert("RGB").resize((N, N), Image.LANCZOS), (k % 8 * N, k // 8 * N))
S.save(os.path.join(sys.argv[1], "screens_a.png"))
