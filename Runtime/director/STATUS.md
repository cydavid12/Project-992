# Director: where it stands (25 December)
Resume here. How things work: `API.md`. Owner's decision: one set path per place; the Porsche follows it, everything else stays live.

| Place | Path | State |
|---|---|---|
| Miami | `paths/miami.json`, 22.7 km loop, about 60 min driven (47 min estimated in the file), 124 tiles | **works**: last two trials (4.8 simulated hours, 90 km): never left the path, no contact, no red light, hardest braking 2.7 m/s2 |
| New York | `paths/new-york.json`, 31.3 km, **about 2 hours** with its 278 signals, not 73 minutes | drives whole laps, no gridlock in two trials of 2.1 h; still leaves the path about 5 times a lap around 6th Avenue and West Houston Street, and one bus touched the Porsche. **Do not build tiles between Carmine and Houston Street from it yet** |
| Tokyo | none | graph for the whole long drive is being built; then `make_path.py tokyo` |
| Dubai | none | first attempt was 109 km of detours: lanes or roads near Jumeira Street and Sheikh Zayed Road are missing from the graph; find out which |
| Other six | none | open lines, not loops: need a tunnel join from end to start |

Without a path a place is driven freely, as before.
Miami's start: Ocean Drive is one-way south above 5th Street (OpenStreetMap), so the path runs from 15th Street south, not from 5th north.

**Tools:** way points in `paths/points.json` -> `make_path.py <place>` (also copies to `Runtime/app/director/paths/`). A path belongs to one exact graph: `build_all.sh` makes both. `tests/longrun.gd` checks; `tests/report.py` tabulates.

**Open faults:** New York as above; Norway's graph lost its through road (331 of 469 km) and tunnel mouths; the one red light crossed by 0.1 s in Miami on a slow approach has not come back, but its cause is not fixed; long vehicles sometimes touch neighbours in turns; about one car in two hours appears in view.
**Not done:** 7-day and 30-day runs. One 24-hour tour ran before the paths existed: 873 km, no contact, no red light, but the Porsche stood 24 minutes once and places changed up to 65 minutes late; to be repeated.
**Requests waiting:** rt/cast `guests(list)` (cars and obstacles the cast draws; signature fine, not answered yet); lamps following `signals(r)` with rt/runtime (message sent); parked cars with rt/streets (message sent); Swiss Grimsel only June to September; Tokyo weekend closures; rebuild with eclipse-sumo 1.29.0.1.
