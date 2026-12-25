# Wynwood murals

25 walls and 40 small pieces. Eight walls stay drawn in code: coral_cut, two_parrots, blue_heron, palm_fan, split_leaf, one_curl, bent_stripes, warp_diamonds. Fifteen more are paintings in `Runtime/facades/mural_src/` (faces, a jaguar, an iguana, birds, a reef, flowers, koi, a dancer, a still life, an octopus, a colour field). BRUMA and SOLARA are throw-ups sprayed on a painted ground. Tags are thin spray: width and mist follow how fast the hand moves. Shutters and doors are paintings; a shutter also gets the 0.11 m metal rib.

`murals.py` cannot invent those paintings again. It cover-crops them, then adds roller, sun fade, drips, overspray and the joints. Paint stays covered. It opens along the panel joints, and where a slow crest of the plaster crosses a joint. Rebuild: `python3 Runtime/facades/murals.py` (about 50 s, two threads). The atlas is gitignored under `cache/`.

One atlas, `murals_a.png`, 4128×11396. Long side 2048 px. BC7 plus mipmaps is 59.8 MB. An 8 px gutter repeats the edge colour. `murals.json` holds id, metres, wall kinds, night wash in cd/m², and uv (u0, v top, u1, v bottom). A small piece stores a positive wash. The mesh passes it negative so the shader cuts the hole.

Placement is unchanged: seed 992, camera side of km 17–19.5, longest free rectangle, never across a window. `style.py` makes low houses beside that stretch blank stucco. `mural.gdshader` lays the picture on the wall's own relief and dirt. Emission is a few nits.

Street pictures: `Handoff/renders/facades/murals_wall_day.jpg` and `murals_wall_night.jpg`, 10 m, 54°, sunflower shutter and the tag KOS on word_bruma. They are a Python view of that shading, not an engine shot. Contact sheets are `murals_1.jpg`, `murals_2.jpg`, `murals_3.jpg`, `murals_small.jpg`.

Not checked: packed Miami tiles, Godot, a Mac, or the review score. `skimage` and cairo were not used. Real footprints were not placed; the rule was checked on synthetic walls. Adding `style.py` changes the worldgen state hash, so the next Miami load rebuilds. A non-power-of-two atlas height may be padded by the importer; that was not measured.
