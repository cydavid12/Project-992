# Dubai: first version
**Works:** 1,200 m lap, 17-23 m/s, one lane change; golden hour with a tapering 828 m tower ahead; viaduct, station, passing metro train; two flyovers, underpass; 109 movers; dust, street life. Pipeline check: ready.

**Measured (Linux, 4 threads, draft car unless noted)**
- Loop frame 0 / 1800: mean difference 0.83 of 255 (800 px, 24 samples); vehicles match within 5 cm.
- Arrival end / loop 720: pose identical; picture 2.27 of 255 before the lane-dash fix; re-check pending.
- 800 px, 24 samples: 109-136 s a frame. Hero, final quality, 1280 px, 40 samples: 441 s.
- Peak memory 6.6-7.0 GB loop, 8.9 GB arrival, 8.5 GB final hero: **over the 6 GB budget**. The set alone is about 2.3 GB.

**Still wrong**
- Pale tower at upper right is plain; pavement is too clean; cabinet is a plain box.
- Lighting is fixed: no sunset-to-dusk change. Tower lights rise with distance, not floor by floor.
- Asphalt texture changes slightly at the arrival join.
- Departure has no traffic ahead.

**Never rendered:** moving sequence, interpolation, most frames, final-quality joining clips, Mac timing.

**Left out:** desert approach, dunes, sound barriers, power lines, riveted ducts.
