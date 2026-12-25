# App: open work (25 December)

**Memory, measured on the software renderer, balanced, km 0.7, 320x180, new city:** all graphics 1675 MB before, 1187 MB after (room for 16 instead of 64 reflection probes).
At 2560x1440: 1.73 GB. Whole app about 2.8 GB balanced and 3.4 GB ultra at 2560x1440: estimates. Nothing measured on the Mac.

Open, in this order:
1. Speed cuts from the Mac's `--profile` table (needs the table). Shadow switches: `API.md`, "Shadows".
2. The streaming budget counts only the tiles' own data (20 to 81 MB of 2500 allowed), so it guards nothing in Miami; it should follow the engine's own memory figure.
3. The first visit to km 3 takes 23 to 25 s to load on the software renderer, almost all on tile (9,2), which loads in 11 ms without a renderer. Shader building is suspected, not proven.
4. "City was still loading" in a report: seen at km 11.6 with no tile missing; probably a detail level still being swapped. Not solved.
5. A continuous long drive, `tests/desktop.sh 2` and `tests/hitch.gd` have not been run since the no-menu change and the shadow cut.
6. At a refused start keep the last good picture instead of quitting; `tools/package_mac.sh` must stop when road graph and path do not belong together.
7. Ladder pattern in rain streaks (`core/fall.gd`, `fall.gdshader`); throttle to engine sound, pull to wing, pitch and exhaust; palm fading; car 8 m above Julia Tuttle.
8. Far skyline: `BRIEF_SKYLINE.md`.

Proposals to other tracks: ocean `bed_from_world.py:58`, a 4 m grid instead of 2 m saves about 52 MB; nature, compress the 1024 masks in `nature_world.gd` (4 MB each);
worldgen, houses in 64 m cells instead of one mesh per tile (day shadows), and what is slow in tile (9,2).
