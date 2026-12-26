# holiday: Miami on its days, by the Mac's date (branch fin/holiday)
READY @@

**What** `Runtime/app/core/holiday.gd` (new, one loader; the table `SETS` in it is the one place that says what is on which day). Miami only.
| set | days | where |
|---|---|---|
| christmas | 1 December to 6 January | warm white strings round 94 % of the palms along Ocean Drive, Collins Avenue, 15th Street, Brickell Avenue and the corner of Lincoln Road; 76 real hotel fronts of the build: strings on the roof edge (60 %), garlands with bows and lamps on porch and balcony edges (62 %), a tree on the porch (55 %), wreaths (60 %); coloured lamps on the rails of both drawbridges, they rise with the leaves |
| New Year's Eve | 31 December 16:00 to 3:00 | the same, strings from palm to palm on Ocean Drive, 90 % of the roof edges, crowd density x 1.7 |
| valentine, pride, independence, halloween, thanksgiving | 12 to 14 February; 25 to 30 June; 2 to 4 July; 24 to 31 October; fourth Thursday of November and three days | coloured strings only, fewer palms and houses, no evergreen |
- Lamps come on one string after the other from about a quarter of an hour before sunset; by day only the wire shows. A set that begins or ends while driving goes on or out in seconds, then its nodes are freed.
- Palms come from the plant lists of the tiles (kind, place, height, wind), so they fit any new build. Fronts: `Runtime/facades/holiday.py` measures the finished GLB files (roof line, longest projecting edges, free porch floor) into `core/holiday.json`; `facades/install.sh` runs it again after each build.
- Lamps are worked out in one shader from the trunk's surface: never smaller than .8 pixel, dimmer instead, and their mean where they run together. Light on the bark and on the pavement in the same shader; no engine lamp, no texture.

**Cost** at most 4 draw calls and 60,000 triangles by construction (lists have fixed sizes); test drive on Ocean Drive: @TRI@. No texture reads, no shadow, no pass. Transparent pixels: the trunks, once, and a pool of 3 m at palms nearer than 160 m. Choosing what is near, every 16 m: about 1 ms on this machine. Other days: a look at the date once a second; two shaders more in core/warm.gd.

**Tests** @TESTS@

**Files of others, few lines** `app/main.gd` (1), `cast/godot/cast.gd` (1, crowd), `cast/godot/events.gd` (1: the old `holiday_lights` / `halloween_lights` strings across the street are dropped in Miami, they stay elsewhere), `facades/install.sh` (1).

**Pictures** @PICS@

**NOT checked** @NOT@

**Still fake** @FAKE@

**Off** `--no-holiday`, or `Holiday.off = true`. One day: `--time=2026-12-26T19:30`.
