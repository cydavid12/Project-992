# Dubai: handover to the real-time team
Second Cycles pass stopped for Operation 48. No final-quality stills of the last look; `pass2_preview_*` are low-sample previews, tunnel and street from before the last haze and light fixes.

**Reuse**
- `layout.py` (numpy only): 1,200 m lap, lanes, grades, tunnel, lane change.
- `place.py`: viaduct, station, flyovers, signs, cabinet, palm pits, shop row, people paths, road wear.
- `mats.py`: paving, sand gutters, station glass, sand ribbons.
- `scene.py`: traffic gaps, lights. `dubai_events.py`: events.

**Light:** sun 2.2 degrees high, 18 degrees right of the road; AgX, exposure 1.05 outside, 1.5 in tunnels, eased.

**Looked most real, and why**
- Haze by distance, but weak and grey within 150 m: sun-coloured haze turned dark glass orange.
- Office lights dim while the sun is up.
- Uneven palms, dusty edges, lit tunnel rings.

**Still fake:** smooth road, plain tower faces, repeated ceiling lights, stiff people.

**Measured:** peak at final quality 6.53 GB departure, 7.33 GB arrival (over 6); loop 5.93 before later additions. 15 consecutive frames showed no popping, before the last look. Spin gap 5.3 m, calculated.

**Not checked:** loop and arrival joins after changes; events with the new supercars.
