# Tokyo report (Cycles pass stopped 25 December for the real-time change)
**Reuse**
- Layout: `lap.py` (565 m lap, signals, stop), `set.py` PLOTS, `loop.py` street_b.
- Shops: `hero.py` puts World/stores rooms under Tokyo floors; store beside the stop, arcade and screen corner facing the camera.
- Films: `gen_screens.py`, eight original loops plus moving layers. `films()` gives the mean colour for each screen's lamp.
- Materials: `kit.py` (wet, worn, grime). Lights: `lighting.py` KINDS.
- Assets: `fetch_assets.py`, `gen_signs.py`, `sources.json`.

**Most real, and why:** coloured screens mirrored in wet road; deep stocked shops; umbrellas against bright glass; wires; rain crossing lamps.

**Looks fake:** plain tower lobby, clean rails and posts, dark far windows.

**Measured** (1280x832, 2 samples): loop frame 1090 6.36 GB, 700 6.81; departure 5.70. At 2560x1664, 1 sample: 8.35. The 6 GB target is missed. 960x624, 24 samples: 220 s.

**Never viewed:** small-window rooms, litter, kerbs, lobby posters, brighter shops, merged new road (it builds). Flicker, seams, arrival memory, tunnel mouth not re-checked. `stores_draft_960.jpg` predates these; other stills predate this pass. No events built.

**Shared bug:** `traffic_people.seated(gloves=True)` needs weights `w`, which people_body no longer keeps; `loop.dense_weights` works around it.
