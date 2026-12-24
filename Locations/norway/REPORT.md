# Norway: report
**Works:** 960 m lap, 60 s, real sky for 24 December 02:50 (full moon, sun 35 degrees down). Granite cutting, headland tunnel, bay with edge stones, low bridge, lit cabins mirrored in the water, crane, fishing boat, one oncoming car. Slower through the village.

**Tunnel:** mouths follow the cliff: arch of cut granite, retaining walls, icicles, lanterns, blown-in snow, wet tracks drying over 45 m. Exposure eases 0.55 EV. Departure and arrival use `build_link`; both end in the shared dark section.

**Measured** (640 px, 24 samples, mean of 255): frame 0/1800 0.76, arrival 360/loop 720 0.68, departure 0/loop 0 0.88. Hero 1280x832, 48 samples: 446 s with other renders running, 4.95 GB.

**Still wrong:** far peaks smooth, stepped shading; cabins and boat small; wake barely visible; at departure frame 0 the link's overhead sign and lamps pop in inside the distant mouth (0.2% of pixels); oncoming lane closes just inside it.

**Unseen:** moving video, interpolation, Mac, village close up, moored boats, the exit mouth from outside.

**Left out:** waterfall climb, change to basalt, tighter reflectors, lane change.

**Shared faults:** car beam lamps sit behind the lens (few direct samples); `carve_surface` bridges trench distant hills; `far_ring` aliases; `build_link` needs the neighbours' textures (`fetch_polyhaven.py --use iceland`, `--use nocturne`); clear sky needs `World/sky_fetch.py`.
