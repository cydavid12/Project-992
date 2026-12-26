# holiday: Miami on its days, by the Mac's date (branch fin/holiday)
READY 13e1827 (second hand-in; the first, 746fe92, is in main). The first was merged before anybody had seen it. Then the lead's picture of the real city showed it (software renderer, km 1.2, 26 December, night): palms wound, swags lit, no faults of drawing. Mended after it: lamps came out neutral white instead of warm, wreaths too green and without lamps, the first row of park palms stayed dark. The second state was drawn once on a bench (real palms and sky, bare ground, no hotels): warm, both rows lit. Its hotel fronts, wreaths, trees, day and dusk have not been seen.

**What** `Runtime/app/core/holiday.gd` (new, one loader; the table `SETS` in it is the one place that says what is on which day). Miami only.
| set | days | where |
|---|---|---|
| christmas | 1 December to 6 January | warm white strings round 94 % of the palms along Ocean Drive, Collins Avenue, 15th Street, Brickell Avenue and the corner of Lincoln Road; 76 real hotel fronts of the build: strings on the roof edge (60 %), garlands with bows and lamps on porch and balcony edges (62 %), a tree on the porch (55 %), wreaths (60 %); coloured lamps on the rails of both drawbridges, they rise with the leaves |
| New Year's Eve | 31 December 16:00 to 3:00 | the same, strings from palm to palm on Ocean Drive, 90 % of the roof edges, crowd density x 1.7 |
| valentine, pride, independence, halloween, thanksgiving | 12 to 14 February; 25 to 30 June; 2 to 4 July; 24 to 31 October; fourth Thursday of November and three days | coloured strings only, fewer palms and houses, no evergreen |
- Lamps come on one string after the other from about a quarter of an hour before sunset; by day only the wire shows. A set that begins or ends while driving goes on or out in seconds, then its nodes are freed.
- Palms come from the plant lists of the tiles (kind, place, height, wind), so they fit any new build. Fronts: `Runtime/facades/holiday.py` measures the finished GLB files (roof line, longest projecting edges, free porch floor) into `core/holiday.json`; `facades/install.sh` runs it again after each build.
- Lamps are worked out in one shader from the trunk's surface: never smaller than .8 pixel, dimmer instead, and their mean where they run together. Light on the bark and on the pavement in the same shader; no engine lamp, no texture.

**Cost** at most 4 draw calls and 60,000 triangles by construction (lists have fixed sizes); test drive on Ocean Drive: at most 44,886 (159 rows of palms and trees, 134 strings, 71 swags, 23 trees and wreaths). No texture reads, no shadow, no pass. Transparent pixels: the trunks, once, and a pool of 3 m at palms nearer than 160 m. Choosing what is near, every 16 m: about 1 ms on this machine. Other days: a look at the date once a second; two shaders more in core/warm.gd.

**Tests** `tests/holiday.gd` 42 checks, 0 failed (24 dates, New Year's midnight and 6/7 January at the wheel, lights there from 250 m or more, budget, tile and origin changes, drawbridge raised, nothing left behind). `all_scripts.sh` 176 scripts, 0 do not load. `tests/run.gd` 268 checks, 0 failed, with the second state on origin/main of 10:21 UTC. The app itself, headless in the built city at km 0.86, 26 December 20:00: 53 palms, 118 strings, 50 swags, 20 trees and wreaths hung, no script error.

**Files of others, few lines** `app/main.gd` (1), `cast/godot/cast.gd` (1, crowd), `cast/godot/events.gd` (1: the old `holiday_lights` / `halloween_lights` strings across the street are dropped in Miami, they stay elsewhere), `facades/install.sh` (1).

**Pictures** in `Handoff/renders/holiday`: `city_km1_2_first.jpg`, the FIRST state in the real city, taken by the lead; `bench_second_state.jpg` and `_near.jpg`, the second state on the bench (the loose dashes at the right are roof edges whose hotels the bench leaves out).

**NOT checked** Metal, MetalFX, frame time, crawling in motion, the look by day. Whether the crowd on New Year's Eve really grows (only the factor is tested). Yachts have no lights: no standing yachts were found in the city. Art Week has no set of its own; fireworks belong to skyshow. No big tree at Lincoln Road.

**Still fake** trees stand on hotel porches, not behind shop glass; the pool of light is a flat disc and does not climb a kerb; swags are 9 cm thick shells with drawn needles.

**Off** `--no-holiday`, or `Holiday.off = true`. One day: `--time=2026-12-26T19:30`.
