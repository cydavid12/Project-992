# App: open work (25 December)

**Memory, measured on the software renderer, balanced, km 0.7, 320x180, new city:** all graphics 1675 MB before, 1187 MB after (room for 16 instead of 64 reflection probes).
At 2560x1440: 1.73 GB. On the Mac, balanced, 2940x1912: 2.66 GB in Ocean Drive, 2.98 GB in Brickell (driver's total; textures and buffers 1.9 and 2.2 GB).

Open, in this order:
1. Speed: the cuts of `core/speed_plan.gd` are counted and seen on the software renderer only. The Mac has to time them (commands: `API.md`, "What do the time marks themselves cost?" and "Speed cuts"); target 33 ms.
   Not possible: taking plants out of the depth pre-pass. The engine has no such switch for solid materials, and SSAO, SSR and our air pass read the normals written there.
2. Done: the streaming limit follows the engine's own figure for textures and buffers (`engine_mb` in core/streamer.gd, `graphics` in core/presets.gd). The driver's total cannot be used: on Metal it counts whole heaps of 128 MB. Whether the limits are right shows on the Mac.
3. The first visit to km 3 takes 23 to 25 s to load on the software renderer, almost all on tile (9,2), which loads in 11 ms without a renderer. Shader building is suspected, not proven.
4. "City was still loading" in a report: seen at km 11.6 with no tile missing; probably a detail level still being swapped. Not solved.
5. A continuous long drive, `tests/desktop.sh 2` and `tests/hitch.gd` have not been run since the no-menu change and the shadow cut.
6. At a refused start keep the last good picture instead of quitting; `tools/package_mac.sh` must stop when road graph and path do not belong together.
7. Ladder pattern in rain streaks (`core/fall.gd`, `fall.gdshader`); throttle to engine sound, pull to wing, pitch and exhaust; palm fading; car 8 m above Julia Tuttle.
8. Far skyline: `BRIEF_SKYLINE.md`.
9. Brickell at 10:00 is dark because the exposure knows only the open sky: exposure value 13.59 there and on open Ocean Drive alike, cloud shade 1, not in a tunnel, no cover on the picture (the start show's black cover exists only in the running wallpaper).
   A driver's eye or camera would open up under crowns and between towers; `use_meter` in rt/light is declared but read nowhere. For rt/light: measure the light at the car (its reflection probe, or the engine's meter) and let `ev_bias` follow it slowly, about +1.5 stops here (`--switches=brighter` shows that picture).

Proposals to other tracks: ocean `bed_from_world.py:58`, a 4 m grid instead of 2 m saves about 52 MB; nature, compress the 1024 masks in `nature_world.gd` (4 MB each);
worldgen, houses in 64 m cells instead of one mesh per tile (day shadows), and what is slow in tile (9,2).

**After merging main (25 December, evening):** `patches/worldgen_once.patch` was redone for the new facade shader; that facade part has not been compiled or drawn yet.
**Far skyline in the packaged app:** `main.gd` reads `../skyline/skyline.gd` beside the app folder and `tools/package_mac.sh` does not mention it, so the packaged app
would very probably have no far towers (it leaves them out without a word). Copy the folder in with `tools/plug_in.sh` and load it from `res://` before packaging.
**Brickell picture** (`Handoff/renders/app/brickell_brighter.jpg`): this machine's city has water instead of road there; it shows only the brightness.
