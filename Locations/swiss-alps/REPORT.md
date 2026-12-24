# Swiss Alps report
**Works.** `scene.py` (Scene API 1): a 738 m closed circuit on a cleared pass road, two wide bends, a short spur tunnel, reservoir, snowbanks with dirty plough edges, spruce forest, cable car with moving cabins, two oncoming vehicles, packed snow on the car's arches and sills (none at the exhausts). Motion check passes; bends 50 m radius, rear tyres follow them.

**Measured.** Loop frames 0 and 1800 differ by 0.16 % mean (render noise). Final quality, 1280x832, 48 samples, 4 CPU cores: 667 s and 887 s per frame; peak 6.2-6.3 GB (above the 6 GB worker limit). Sunlit snow below clipping (99th percentile 204/255).

**Wrong or unverified.**
- Portal wing walls render as plain tan slabs; headwall stones oversized.
- Road reads pale and salty; tyre tracks weak. No cabin in either still.
- Departure: one tunnel frame viewed; its dark end never rendered. Arrival: lit frames viewed after a fix; not compared pixel-wise with loop frame 720. In-loop tunnel exposure never rendered.
- `Tools/render_mac.sh --time` and interpolation not run.
- Lining change toward Amalfi/Iceland is the library's default only.

**Left out.** Rock gallery, village (no visible site found), switchbacks, saddle, snowfall, powder slide. Earlier draft files are unused.

Pictures: `Handoff/renders/swiss-alps/` hero, tunnel_mouth, seam_pair.
