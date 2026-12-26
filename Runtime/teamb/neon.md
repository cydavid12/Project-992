# neon: tubes, signs and their light, Ocean Drive and Collins (branch fin/neon)
READY b2ad6fb (origin/main merged; this line comes after it)
## Taken over from the unfinished commits (25 December)
Good and kept: letters as distances with real tubes, tubes as ribbons, wall light worked out in the wall's own shader, one picture of the district for road and cars.
Wrong, repaired: the light picture was never switched on (`_attach_neon` was not called), 6 of 19 shaders did not compile or had lost the light in the merge, letters were read at twice their scale,
the grey houses stayed grey (tubes were left out on every storey with balconies, and 34 of 71 fronts had next to no wash).
## Better
- Each hotel has a light plan (`fx/neon.py: lights`): two gases, a wash, and a manner: tubes and wash, tubes only, wash only, or dark. No plan comes again within three houses,
  a dark house needs five lit ones before it, a front wider than 16 m is never dark, one wider than 24 m has everything. The grey 38 m front of `q_ocean_night` (ORQUIDEA) is one of those that now carry tubes.
- Tubes along eyebrows or balcony edges, parapet, stepped crown, ribs, fin or pylon, porch roof; white-hot core, coloured halo, every 2.3 m its own strength, dark joints and weaker ends; about one sign
  in twelve has a bad piece now and then, one in forty a dead one.
- Collins: the slab hotels from 15th to 26th Street and 35 of 145 houses of km 25 to 29.7 (hotels, motels). Names stay invented.
- On from the lamps' own level: 0.15 to 0.65 of `p992_night`, each house at its own moment (about 17 to 24 minutes after sunset, worked out, not watched), all night.
- Pavement, road, Porsche, traffic, people, umbrellas, hedges and furniture take the colour.
## Cost, counted (no times: software only)
| | before | now |
|---|---|---|
| 19 fronts of Ocean Drive, triangles level 0 / near / level 1 | 207,968 / 197,718 / 51,582 | 208,032 / 197,466 / 51,946 |
| surfaces (draw calls if all are in view) level 0 / 1 | 246 / 171 | 265 / 184 (one tube mesh a house) |
| lamps before the hotels | up to 3 of 13 m reach, for each pixel in reach | none (`neon.most` = 0) |
| light sheets lying over the pavement | 2 a hotel | none |
- Wall pixel at night: no read; at most 3 straight tubes and 2 storey edges, about 150 sums; nothing by day. Letters: 1 read (1 before), up to 5 more only on the sides of letters wider than a pixel.
- Road and pavement pixel at night: 1 read of a 512 x 256 RGBA8 picture (0.5 MB), 2 when wet, about 15 sums. By day one comparison.
- Cars, Porsche, people, cloth, hedges, furniture: 2 reads a CORNER at night, no read a pixel, 10 to 30 sums. Six more interpolated numbers on cars.
- Processor: 1 microsecond a frame; every 24 to 32 m of driving the picture is put together anew, 0.27 ms at worst (headless, without the upload of 0.5 MB). Loading: 17 ms for 9 pictures.
## Needs: only the fronts, no new state, no new city tiles
`Runtime/facades/install.sh miami` (build.py and pack.gd, 5 to 10 minutes on a free machine; puts the fronts into the packed tiles again), then `Runtime/app/tools/plug_in.sh`.
Without it the old fronts keep working with the three lamps as before.
## Tests
`bench/test_neon.py` 12 checks, 0 failed (new). `bench/test_neon_shaders.gd` 19 shaders, 0 failed (new; it found the 6). App `run.gd` 290 checks, 0 failed; `steady.gd` 100, 0; `all_scripts.sh` 181, 0 do not load; `check_assets.py` passed. `test_deco.py` ok; `test_collins.py` 0 failed (its stand-in for the sign sheet now returns what the sheet returns; checks unchanged).
## Pictures
`Handoff/renders/neon/ocean_choice.jpg`, `collins_choice.jpg`: composition by `bench/neon_view.py` (the sums of the shaders written out in Python, real geometry, 5 seconds), NOT the engine: no street lamps, plants, cars; glass is flat
## NOT checked
**No picture from the engine yet**: my drawing job waited 20 minutes in the queue without a turn. First picture first: strength of the wash, halo of the tubes, letters. Knobs: `power` and `reach` in `lights()`, `TUBE` in `tube.gdshader`, `CD` in `fx/neon.py`.
Metal, frame time, motion (sparkle of far tubes), rain, dusk by eye, the whole facade build with this (27 fronts were built), the light on the real cars and people in a picture.
## Still fake
From 620 m a front is a painted box without tubes. Walls light only themselves, not their neighbour. The light on the ground knows no shadow of cars or umbrellas. Windows of a floodlit house do not mirror the tubes opposite.
Not done: the plain city houses of `places/miami/beach.py`, Wynwood and downtown got no new light.
## Off
`--no-neon-light` (ground, cars, people; the three lamps come back); `lights()` returning mode "dark" for all, then `install.sh`.
## Files of others, few lines
`light` none; `streets`: road.gdshader, road_wg, pave.gdshaderinc, marks, paint_wg; `vehicle`: body.gdshader, traffic.gdshader; `cast`: folk.gdshaderinc, events.gd (neon wave uses the real signs); `app/main.gd`, `project.godot` (3 shader globals),
`plug_in.sh`, `facades/build.py` (`--few`), `pack.gd`, `places/collins.py`, `fx/coast.py`, `mimo.py`, `godot/shot.gd`.
