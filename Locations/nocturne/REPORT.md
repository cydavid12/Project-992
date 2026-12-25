# Nocturne: second pass, stopped early (move to real time)
Pictures: `Handoff/renders/nocturne/pass2_*.jpg` (800-960 px, 16-24 samples), made before the last light, asphalt and event edits. Other files there are pass 1.

**Reuse**
- Layout: `plan.py`, `noc_place.py` (trestle, arches, granite block with portals, quay). `noc_forms.py`: tram, track, tower relief, posters, cables.
- Materials: `noc_mats.scan` with six CC0 scans (`fetch_assets.py`, `sources.json`): stone, brick, rusty paint, setts, paving, slate; add soot, rain runs, wet film.
- Shops: `HERO`. Lamps: `scene.lights`, `tower_lamps`.

**Most real:** blue cloud against amber lamps, long wet reflections, layered haze, rusty columns, lit arches, steep light from below on the tower.

**Cost:** car drops as separate moving instances took two thirds of render time; one merged mesh halved it (2.04 to 1.00 s per sample, 384x250). 960x624, 24 samples: 147-190 s. Peak 5.7-6.3 GB. No new hero-size timing.

**Weak:** car and near road too pale (edited, not re-rendered); drops invisible; figure tiny.

**Never verified:** rain through the joins (`joins.py` written, not run), 12-frame flicker, new seam pair, tunnel mouth close-up. Events: figure and tower strike seen once; moon and searchlight failed, car out of view; all three edited, not re-rendered. No ghost tram.
