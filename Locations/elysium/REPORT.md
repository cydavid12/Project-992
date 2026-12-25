# Elysium report
**Works (stills viewed):** 696 m circuit, 60 s: pale passage, root cavern, cedars, dark span, silver meadow. Floating masses, falls, cloud sea, one oncoming car. Both leads, themed lining.

**Closure** (480 px, mean of 255): loop 0/1800 0.32; departure from loop 0 0.69; arrival into loop 720 0.17. Track closes exactly.

**Cost** (4 CPU cores): final hero 1280x832, 48 samples: 419 s, **10.65 GB: over both the 6 GB and 9 GB limits**. Draft peaks at 9.25 GB; the draft car takes about 3 GB. Final build 48 s with cached car, about 5 min without.

**Wrong:** near cloud still slightly foam-like. Cavern dark. Pale cut left of the bridge. Sun shafts barely show. Daylight visible at the departure's last frame (tunnel library).

**Never seen:** any moving clip, interpolation, Mac timing, the flock (built, in no still), basin waterfall, cloud-shadow drift, final-quality clips.

**Left out:** lane change (one lane each way), stop, rare events, alternate forest, falls and moor roads of the draft.

**Setup:** `fetch_assets.py`, then `World/vegetation_setup.sh`. Hero, seam and mouth stills predate the last merge of main.

**Shared fault:** World's cedar needles are about 1 mm wide, so cedars look bare; `plants.full_cedars` widens them here.
