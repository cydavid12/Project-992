# The driven road
Roads and bridge decks of the city tiles, judged by colour and wear at 0.2 to 5 m from 2 m up. No parallax.
- **Road coordinates in the mesh** (`lane_uv.py`): every lane border lies on a multiple of 3.6, slabs are 6 m. So seams, joints, tyre paths, oil and patches need no texture. In junctions trust is 0 and only the wear map counts.
- **Asphalt**: strips per lane in different greys, wavering seam (open or tarred), cross cracks, rectangular patches and trenches, dark polished tyre paths, oil in the middle and more of it before lights, skid marks, pale parking, dirt, sand and leaves at the kerb.
- **Concrete**: slabs with their own tone, open joints, dirt beside them, few asphalt fillings; decks have joints only every 30 m.
- **Water**: pores darken first, then a film shines, then puddles in ruts, hollows and at the kerb. Drying: tyre paths first, cracks and hollows last.
- **Scans**: free CC0 only, already in ASSETS.csv: `asphalt_02` (layer 8), `concrete_floor_03` (layer 7), `aerial_asphalt_01`.

Texture reads per road pixel, counted in the code, not measured: near 8 to 10 (12 to 14 in patches) before, 6 to 8 now; beyond 80 m 4. Paint unchanged, 4 to 6. In exchange there is more arithmetic (about 25 value noises near the camera), whose time on the M5 is unknown.

Pictures `Handoff/renders/asphalt/driven_*.jpg` are **not from the engine**: the shader's own code, run as C++ on the real scans with a simple sun, sky and tone curve, without lane paint, kerbs, cars or shadows. They show colour and wear, not the final light.

Values: `regions.json`, miami, `road` and `concrete`. Only `python3 demo_driven.py` scenes were built so far, no city tile. `godot/driven_shot.gd` renders them in the engine.
