# Wynwood murals and houses

**Pictures.** 24 walls and 40 small pieces, all our own. Nine walls are painted by code (`mural_hands.py`: flowing bands, orbs, leaves, colour fields, halftone, the lettering SOLAR and BRUMA); fifteen are stored paintings in `mural_src/` that no script can make again. Tags, paste-ups, shutters and doors: `murals.py` with `spray.py`. Rebuild: `python3 Runtime/facades/murals.py` (about a minute); a city build does it by `Runtime/places/miami/make_murals.py`. One atlas `murals_a.png`, 4128 x 10724, 56 MB as BC7 with mipmaps; `murals.json` holds id, metres, light at night (cd/m2) and uv (u0, v top, u1, v bottom).

**Houses.** `Runtime/places/miami/wynwood.py`, km 14 to 21 of the drive, shared out by `style.py`. A low house gets a kit: warehouse, gallery, workshop, shops, metal shed; between 11 and 46 m it becomes new flats with loggias. `plan()` says which walls are painted, in the order of the drive, so that one picture does not come twice within 300 m; a long wall without openings always is. The picture is the wall itself: same quads, holes for doors and windows left out, so nothing is drawn twice and paint never crosses a window.

**One material.** `shaders/mural.gdshader` draws all these walls, bare and painted: plaster, concrete block, brick or cast panels (joints worked out in the shader), patches over old tags, the same dirt as `wall.gdshader`. `wyn_glass`: panes with rooms, galleries and photographed shops. `wyn_bits`: small metal. `wyn_mesh`, `wyn_wire`: chain link, overhead cables.

**Trap.** A shader that does not compile gives white walls and no error where one looks. `godot --headless --path Runtime/app -s "$PWD/Runtime/facades/bench/test_shaders.gd"` compiles every shader of every place; `pack.gd` stops with an error too.

**Look and test.** `python3 Runtime/facades/bench/slice.py 18.0 18.5` builds half a kilometre of the real city in about two minutes from the prepared district of the last city build, `slice.sh` draws it. `python3 Runtime/facades/test_wynwood.py`: rules on an invented street, no city needed.

**Off.** `classify` in `style.py` without `wynwood()`, then build the city again.
