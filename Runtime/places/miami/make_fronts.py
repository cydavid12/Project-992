"""Pictures for the shop fronts -> <out>/{rooms,shows,fronts}_a.png, unpacked from Handoff/renders/shops/atlas (made by Runtime/venue/front_rooms.py and front_art.py, committed)."""
import os
import sys

from PIL import Image

SRC = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "Handoff", "renders", "shops", "atlas"))
for a, b in (("rooms", "rooms_a"), ("shows", "shows_a"), ("signs", "fronts_a")):
    Image.open(os.path.join(SRC, a + ".webp")).save(os.path.join(sys.argv[1], b + ".png"), compress_level=1)
