# Amalfi report
**Works (rendered, viewed):** 60 s lap, 656 m: headland tunnel, cliff bend over turquoise water with a stacked village ahead, bridge, village street. Ferry with wake (the loop event), three oncoming vehicles, people, damp patches in the tunnel. Departure and arrival through themed links.

**Measured** (640x416, 24 samples, mean picture difference): frame 1800 against 0: 0.13 %; arrival 360 against loop 720: 0.04 %; departure 0 against loop 0: 0.22 %, mostly the tunnel mouth, where the straight link replaces the bent tunnel. Peak 4.06 GB. Hero (1280x832, 48 samples): 615 s with other jobs running; 640x416: 126-268 s, two jobs at once. Build 70-105 s with a cached car, 330 s without.

**Wrong or never checked**
- No moving clip was watched; interpolated frames are untested.
- Links are 113 m, below the library's 200 m advice.
- The departure join also needs `mossy_rock`, which `--use amalfi` does not fetch.
- The bridge is hardly noticeable from the car.
- Street people and some shrubs look simple close up.

**Left out:** turning scooters, buses, lemon terraces as a feature, deepening arches, snow on the arriving car, rare events.

`build_route.py`, `landform.py` and `route.json` are earlier drafts; the scene does not use them.
