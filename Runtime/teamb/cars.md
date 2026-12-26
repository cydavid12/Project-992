READY 273689e
# Other cars (branch fin/cars, origin/main of 26 December 07:45 merged in)
**Cause of the melted bodies**: the detail reduction gave the painted skin about 2600 of 25000 triangles; tyres, rims and seats took the rest. Paint, glass and plates now have their own strict tolerance (`groups`, `thinner` in vehicles.py). The coarse reducer no longer touches paint nearer than 85 m; it had also begun to tear the bus.
**Thrown out**: our own wedge, hyper, gt, roadster (the grey crumpled one and the open broken one). Whoever still asks for one gets `concept` (`TrafficCar.GONE`), so events go on working. Kerb cars no longer draw exotics by themselves; Miami weights 3 + 3 to 1 + 1.
**New**: `concept`, "Car Concept", Eric Chadwick, Darmstadt Graphics Group GmbH, CC BY 4.0, Khronos glTF-Sample-Assets (row in ASSETS.csv, now also in CREDITS.txt; the credits text used to leave out this track). Its pictures and logos are not used. Own work: `pickup`, `sedan_old`.
**All kinds**: panel gaps, pressed shapes, plate hollow (one picture per kind); American plates, invented badges; lamp prisms and bowls; tyre tread; brake dust; colour shares; dirt by age; soft shade on the road. Exhausts ended about 10 cm behind the bumper at their height (traffic was right): now under it and duller, all cars.

**Build on the Mac**: `Runtime/vehicle/install.sh` (P992_JOBS=8 uses more cores). Needs GitHub once (12 MB, checksum fixed). It remakes all 28 kinds: 17 processor minutes, 32 min on the crowded cloud machine; so roughly 3 to 6 min on the Mac plus the import: an estimate, not measured.
Here: copying /home/user/wt/cars/cache/runtime/vehicle/traffic into cache/runtime/vehicle/ saves the rebuild (same stamp).

**Cost**, triangles at levels 0 / 1 / 2 / 3 (from 0, 12, 32, 85 m), before to now:
| sedan | 32.9 15.8 4.6 1.0 k | 23.9 9.9 3.8 1.0 k |
|---|---|---|
| suv | 35.0 15.9 5.3 1.5 | 25.0 11.1 4.0 1.2 |
| large suv | 31.8 15.7 4.2 1.2 | 25.9 10.9 4.2 1.0 |
| van | 33.9 14.2 4.4 1.2 | 23.8 10.2 4.2 1.1 |
| city bus | 53.5 19.3 6.8 1.6 | 42.6 16.1 4.6 1.3 |
| sports car | 53.9 21.4 7.0 1.5 | 26.7 10.9 4.2 1.3 |
Draw calls unchanged (2 near, 1 beyond 85 m, 1 shadow). Dearer: two more texture reads on paint, three on badges and plates; the shade is one more see-through layer under each car up to 85 m; about 35 MB more texture memory (calculated). Not better: the three-wheeler has more triangles at level 1 (10.7 against 6.1 k; not in Miami).

**Tests**: tests/run.gd 215 checks, 0 failed (7 parts missing here); tests/exotics.gd 196, 0 failed; all 28 kinds built and driven, sizes right; check_assets PASSED.
**Pictures** (Handoff/renders/cars): kinds_1 to 4, test stage, not the city: 6 m and 25 m. They were drawn before the exhaust change; exhaust_raycast.jpg is a plain ray-cast view after it.
**Not checked**: the Mac, times on a GPU, the built city, night, rain, motion, the change of levels, textures packed for the GPU, the shade on steep or uneven road, the full check.gd with the Porsche.
**Still fake**: only one sports car model, without a driver behind dark glass; small light streaks in the shadow of some cars (shadow mesh has gaps); tail lamps look flat and dark by day; sedan, hatch and compact share a family face; round-shouldered bodies; roof rack of the large suv floats beyond 32 m; people in the bus are simple.
**Switch off**: no single switch; go back by reverting the merge and rebuilding.
