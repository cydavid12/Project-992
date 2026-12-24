# Miami report
**Works:** 60 s eastbound bay causeway: palms, tunnel under a planted island, channel bridge, lane change round a slow truck and back, speedboat with wake, port, walkers, beach skyline. Departure ends dark; arrival starts dark. First run `python3 Locations/miami/fetch_assets.py` (one CC0 sky, 75 MB).

**Measured (mean difference /255, 800 px):** loop 0 vs 1800: 0.40 (0.47 at 640 px after the last merge); arrival 360 vs loop 720: 0.11; departure 0 vs loop 0: 0.41; dark joins: 0.44.
**Cost (4 CPU cores, final quality, 1280x832, 48 samples):** 232-296 s per frame, build 269 s, peak 12.5 GB. **Over the 6 GB and 9 GB limits;** the car alone adds about 3 GB. Not timed on a Mac.

**Wrong or weak:** far towers have no rooms; walkers are simple; palms blur softly; the arrival's dark start is a fading black curtain; the skyline travels with the car (no parallax).
**Never checked:** moving playback, interpolation, most frames between stills, the newest car headlamps (the post-merge check used a saved older car).
**Left out:** palm boulevard and hotel canopies, curved ramp, traffic signals, bus lane, cyclists, convertible, warm ventilation chamber, Elysium stone transition, rare-event clips.

Stills in `Handoff/renders/miami/` predate the last merge.
