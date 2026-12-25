# New York: hand-over of real street data
**Files.** `route_real.json`: 18 chapters, 37.8 km, about 73 min, closed. `place.json`: 38th to 53rd Street. `times_square.json`: layout. `place_loader.py`: loader, Godot axes. Rebuild: `geo_fetch.py`, `geo_place.py`, `route_plan.py --check`, `export_layout.py`. Sources: `geo_sources.json` (NYC Open Data; OpenStreetMap, ODbL, credit needed).

**Verified.** Every segment driven in its legal direction; corners checked against OpenStreetMap turn restrictions. Footprints, kerbs, plazas, hydrants, tree sites, subway entrances: survey positions, feet conversion within 4 cm. Known coordinates come out right.

**Partly verified.** Heights: 185 buildings from the 2014 city model, 35 OpenStreetMap parts, 23 footprints with one height. 701 Seventh Avenue corrected by hand.

**Estimated.** Facade styles, screen heights and sizes (on true walls, from memory), infill signs, shops, lamps, signal poles, crossings, objects marked `measured: false`, route times. Ground is flat; real slopes ignored. Timed restrictions unchecked. Only Times Square has building data.

**Film scene.** Stopped unfinished: one 960 px frame viewed with car and crowd (`times-square-preview.jpg`), 6.2 GB. Loop closure, clips, tunnel never rendered. The underpass is invented for the loop and not in the data. Other stills in that folder show the old invented avenue.
