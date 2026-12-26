READY 139d3c4
# Rare cars (branch fin/exotics, origin/main of 26 December evening merged in)
**Better**: six clearly different rare types, all own designs without a marque: wedge (mid-engined), GT with a long bonnet, big open four-seater with company on board, open American cruiser of the fifties in pastel, lifted off-roader, stretched limousine. The free `concept` car stays as every second wedge. Our old designs were never bad: the coarse reducer had torn them. Now rims pay for the levels; panels, tyres and people keep their shape. Lamps stay lit at levels 2 and 3.
**Rarity**: one place, `director/rare.gd`. Drawn on the real road graph at 1 pm: moving 1 in 31 to 41 inland, 1 in 23 on Collins; parked 1 in 14 on Collins (163 bays), 1 in 7 on Ocean Drive (only 73 bays, wanted 1 in 12), Wynwood 1 in 319. The limousine never parks in a bay.

| levels 0 / 1 / 2 / 3 (from 0, 12, 32, 85 m), thousand triangles | file |
|---|---|
| wedge 50.1 25.7 8.7 1.9 | 3.1 MB |
| gt 52.8 23.5 8.7 1.9 | 3.1 MB |
| tourer 55.8 25.5 8.8 1.9 | 3.2 MB |
| cruiser 49.3 21.6 8.5 1.8 | 2.9 MB |
| trail (off-roader) 51.6 24.2 8.1 1.8 | 3.1 MB |
| limo 33.2 16.2 5.1 1.4 | 2.0 MB |

**Cost**: about twice the triangles of a sedan (23.9 9.9 3.8 1.0), on one car in thirty. No shader changed, no extra texture read, draw calls per car as before. Memory per type, calculated: 1.4 to 2.4 MB of mesh and 1.3 MB for its layer of panel gaps; all six about 20 MB.
**Tests**: run.gd 297, 0 failed; steady.gd 117, 0; exotics.gd 245, 0 (new: rarity, sizes, switch); street_life.gd 630, 0 (it failed before: the kerb shares added up to 98; sedan is now 25, nothing changes on the road); all_scripts 204 and 145 shaders, 0 bad; check.gd ALL PASS, 32 kinds; shader_check 0; check_assets PASSED.
One drive of 144 minutes, default traffic, same seed, with and without rare cars: red lights run 0 / 0, contacts with the Porsche 0 / 0, other cars brushing 2 / 2, hard braking 3 / 3. **Only with them**: a compact and a scooter stood over 4 minutes (at 56 and 62 m), one car appeared near. One run each, so chance is possible.
**Build**: `python3 Runtime/vehicle/export/vehicles.py`, then install.sh. The stamp changes, so it would remake all 34 kinds. compact, sedan, concept, motorcycle and box_truck came out byte for byte the same as in the city's cache; so copy `cache/runtime/vehicle/traffic` of this worktree (stamp set by hand on that evidence, not on a rebuild of all 28). No city build needed.
**Not checked**: the Mac, frame times, the built city, rain, parked rare cars in real bays (the cast is not plugged in here), a 7-day run, the new traffic over a long drive.
**Still fake**: simple faces from under 5 m; jagged shade under the limousine's front bumper; ragged edge of the spare wheel's rim; wheels lumpy beyond 32 m; the four guests of the tourer always sit the same way; the limousine's back is only a stretched bench behind dark glass.
**Off**: `Rare.on = false` in rare.gd: none drawn by lot, events still bring theirs.
**Files of others, few lines**: traffic_sim.gd and traffic_sim_next.gd (table, two questions to rare.gd), busy.gd, solids.gd, chase_camera.gd (height), parked.gd (list, sizes), events.gd and street.gd (names), vehicles.py, traffic.gd, longrun.gd.
**Dropped**: the old branch's engine sound for rare cars: never heard, and main's sound.gd was rewritten since. `TrafficCar.engine()` still says revs and load; nobody plays them.
**Branch fin/fleet read, nothing taken**: 900 lines of ambulance, fire engine, bin lorry and road works with shaders of their own, never looked at; main has its own police cars by now.
