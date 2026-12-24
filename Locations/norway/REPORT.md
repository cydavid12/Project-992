# Norway: report
**Works:** 960 m lap, 60 s, 24 December 02:50, real full moon and aurora (sun 35 degrees down). Granite cutting, 178 m bend tunnel, bay with edge stones, low bridge, cabins, crane, bakery, racks, harbour lights reflected in the water, fishing boat with wake, one oncoming car. Departure and arrival use the same tunnel.

**Measured** (640 px, 40 samples, full car build): frame 0 against 1800 differs by 0.68/255 mean, max 85 (sampling noise). Arrival 360 against loop 720: 0.42. Join frames: under 1/255. Hero 1280x832, 48 samples: 387 s on 4 busy cores, 4.66 GB. Build 269 s.

**Still wrong:** far peaks too smooth, stepped shading; cabins and boat small; wake barely visible; faint specks in the headlight pool; flat portal; road snow patches repeat each lap.

**Unseen:** moving video, interpolation, Mac, final quality except the hero, village and bakery close up, moored boats.

**Left out:** waterfall and climb, basalt change towards Iceland, tighter reflector spacing. The shared LINK tunnel section is not used: the join is only dark.

**Shared faults:** car beam lamps sit behind the lens glass; `carve_surface` bridges trench distant hills; `far_ring` aliases; clear sky also needs `qwantani_sunset_puresky` (run `World/sky_fetch.py`).
