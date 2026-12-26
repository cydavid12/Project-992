# Neon, lit signs and what they light
No real lamp anywhere. Three parts:
1. **Sheet** (`fx/neon.py: Signs`): letters are stored as distances (red = inside the letter, green = to the glass tube that follows it), so an edge is as sharp at 2 m as at 80 m.
   Thin strokes get one tube down the middle, thick ones a tube round the inside. `PICTURES`: flamingo, palm, cocktail, sun, fish, star, arrow, bent from lines. Names are invented.
2. **Things on the front**: `lettering(...)` (tubes before painted metal letters with real depth; `style=ACRYLIC` lit faces, `HALO` lit from behind, `neon=False` paint),
   `tube(...)` along edges (`shaders/tube.gdshader`: ribbon that turns to the camera, never under 1.2 pixels, dims instead of sparkling), `picture(...)`.
   All call `lamp(...)`, which only notes where light is. `shaders/neon_on.gdshaderinc` decides when a sign burns: own moment at dusk, rare faults, the wave of the event.
3. **Light they throw**: the wall adds its three strongest signs and the tubes along its storeys itself (`shaders/sign_light.gdshaderinc`, used by `stucco` and `coast`, instance slots 3 to 11).
   The rest reads one picture of the district from above (`neon_light.gdshaderinc`): `bake()` works it out in `build.py`, `pack.gd` copies it to `worlds/<slug>/facades/neon`,
   `neon_city.gd` keeps 256 x 256 m of it round the camera at 1 m a pixel. Left half colour, right half where it comes from. Road and pavement read it once a pixel (twice when wet);
   cars, the Porsche, people, umbrellas, hedges and furniture read it at their corners (2 reads a corner, none a pixel).
   While it is there the three lamps of `Runtime/light/p992_light/neon.gd` stay off (`main.gd _attach_neon`).
   The same text lies in `streets`, `vehicle` and `cast`: change it here and copy it (a test compares them).

**Light plan** (`fx/neon.py: lights`): each hotel gets two gases, a wash and a manner (`both` tubes and wash, `tubes`, `wash`, `dark`); no plan comes again within three houses.
`deco.py`, `mimo.py` and `coast.py` draw it: edge of every storey or balcony, parapet, stepped crown, ribs or pylon, porch roof.

New front with lights: call `tube`, `lettering` or `lamp`; give `S.panels = [[x0, x1, y0, y1, z, r, g, b]]` (nits) for a lit piece of wall or glass and
`S.edges = [r, g, b, storeys, first height, storey height, metres out, 0]` for tubes that repeat each storey.

Cost: see `Runtime/teamb/neon.md`.
Off: `--no-neon-light` (ground, cars, people), `p992_neon_at.w = 0`; the wave: `NeonCity.wave(Vector2(x, z))`.

Test street without a built city (stand-in plaster and ground, sizes chosen by hand, no palms or furniture scans):
```
python3 Runtime/facades/godot/neon/bench.py cache/neon_bench
godot --headless --path Runtime/app --script $PWD/Runtime/facades/godot/neon/bench.gd -- $PWD/cache/neon_bench --prepare
godot --headless --path Runtime/app --script $PWD/Runtime/facades/godot/pack.gd -- bench $PWD/cache/neon_bench/src $PWD/cache/neon_bench/worlds
Tools/draw --path Runtime/app --script $PWD/Runtime/facades/godot/neon/bench.gd -- $PWD/cache/neon_bench /abs/out_ --shots=drive,walk,blade [--wet] [--size=1280x720]
```
