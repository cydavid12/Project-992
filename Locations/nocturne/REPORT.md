# Nocturne: first version
**Works (rendered):** 807 m lap at 11-16 m/s: arches, granite block, iron trestle with shops and awnings, bend towards the quay clock tower, embankment, lane change round a parked van. Freight train overtakes on the viaduct. Rain, split-spire courthouse, suspension bridge, themed brick tunnels with eye adaptation.

**Loop closure:** frame 1800 returns to 0: camera and car under 0.01 mm, lamps and traffic 0.03 mm, rain 0.01 mm. Rendered 0 against 1800 (600x390, 16 samples): mean 3.5/255, cause not isolated. Departure 0 against loop 0: 4.4. Arrival end against loop 720: 4.1.

**Cost (4 cores):** build 80 s; 1280x832, 44 samples: 1,825 s in three strips. Peak 5.6-6.2 GB, once 6.45: **over the 6 GB limit** under the trestle.

**Wrong:** rain restarts at both joins; far end of the departure bore is slightly blue; a lamp crosses the clock dial; courthouse windows are flat panels; headlamps run at 0.3, so dark tunnel sections may not match neighbours. One early draft render of frame 640 hung; not reproduced.

The street still is heavily motion-blurred near the camera; the sign gain changed after the seam pair.

**Never checked:** moving video, interpolation, 2560x1664, Mac.

**Left out:** driving over the bridge, tram, searchlight, ring-shaped freight line, traffic signal, hero stores, landmarks library, events.
