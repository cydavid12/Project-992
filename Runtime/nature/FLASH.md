# Why plants flashed, and what keeps them calm
Found by reading Godot 4.8's own source and our scripts. `tools/calm_test.gd` checks the logic; `tools/flash.gd` + `tools/flash_measure.py` film a drive and count sudden changes.
1. Rows of a MultiMesh were re-sorted every metre. The engine takes the old row of the same number as the plant's last place, so the upscaler and the motion blur got false movement. A changed set now gets a new buffer; an unchanged one is not touched.
2. The change of level lasted about one picture at speed: now 5 to 10 % of the distance.
3. A preset change moved all levels at once: now .15 a second. The grass reach moves slowly too.
4. Tiles appeared at 420 m as whole blocks: now loaded at 860 m, dropped at 980 m, and far cards fade in 1.5 s.
5. Wind took its phase from the place of the root, which jumps when the origin moves, and multiplied time by wind speed: now a number per plant, and the summed drift `p992_drift` of the app.
6. The streamer dropped a tile for memory and loaded it again at once: now 30 s apart.
7. Shadows switched on at the limit: now they grow from the foot. Meshes load on a worker thread before they are needed.
8. (26 December, found by measuring) The engine hears nothing of the place of a hidden node, and takes a new one for something that stood at the origin of the world. In the first picture in which a set of plants is seen, all
   its plants seem to have come from there, hundreds of metres in one picture: motion blur and upscaler tear the whole tree across the street once. `flash.gd`, 13 m at 15 m/s, pictures 10, 12, 20 and 24: false vectors on 8.1, 0.4,
   11.0 and 2.0 % of the picture before, 0 in every picture after. Every kind, variant and level does this once after the start and once more after each move of the origin (8 km). `NatureField._on` now tells the engine; for
   everything else in the app (tiles, cars, people) `app/core/first_sight.gd` does, test `app/tests/first_sight.gd`.
Still so: between 11 and 12 m a level changes within .55 m, ONE picture at 15 m/s; wind is not in the movement vectors (vertex() gets the same p992_time for the last picture and this one), so leaves in a strong wind have no steady past.
The same fault as 1 can sit in every other MultiMesh whose rows change order (the crowd, for one).
