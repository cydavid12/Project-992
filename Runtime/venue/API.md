# Venue (track rt/venue): the ten-place day, tunnels between places, sound, shops, the logbook
Everything comes from the earlier libraries (`World/tunnel*`, `World/stores*`, `Audio/`, `Sources/P992Core`) and is copied into `Runtime/app/venue/` (generated, ignored by git).
```
Runtime/venue/install.sh --build                 # once: assets (about 5 minutes on 4 cores, no Blender), then copy; without --build only the copy
python3 Runtime/venue/shops.py <slug>            # after rt/worldgen's build: choose house fronts (rules: shops_rules.json)
godot --headless --path Runtime/app -s <abs>/Runtime/venue/pack/cut_tiles.gd -- <slug> <abs>/cache/venue      # open the walls in the packed tiles, after EVERY pack
```
**App hooks** are in main.gd, core/wallpaper.gd and director/world_director.gd. `main.venue` is null when nothing is installed; `--no-venue` turns it off, `--no-sound --no-shops --no-collection` single parts.

| Call or field | Use |
|---|---|
| `venue.place_ego(e)`, `settle(t)`, `frame(e, w, delta)` | per picture: own pose before use, other cars' poses, everything else after car and sky |
| `venue.in_passage()` | the car is on a portal road or in a tunnel: do not treat it as off the map |
| `venue.brings(slug)` | true: a tunnel will bring that place, do not cut. False: cut (first start, sleep over two minutes, no tunnel or no built mouth) |
| `core.host = {place, next, left}` | venue tells the director where to be; empty: the director's own clock |
| `part("collection").menu()` / `pick(id)` | lines and choices for the menu: next place, moon, trip log, moments seen, volume, pace of events |
| group `event_player`, method `showing()` -> `[{id, t0}]` | who draws an event says so here; only that counts as seen |
| `--tour=auto\|<slug>\|trip`, `--sound=0..1`, `--arrive="Street"` | the same choices for test runs without the menu |
| settings `place`: `auto`, a slug, `trip` | the clock, one place, all built places in turn (6 minutes each) |

**Tunnels.** `godot/link.gd` one half, `journey.gd` the drive through. Portals come from the director's graph (`portal_out`, `portal_in`, 180 m straight). The bore starts 40 m in; the shape follows lanes and slope of the road.
The next place (road graph and tiles) loads hidden while the car drives to the tunnel; at the join, in the unlit middle, the app changes world. When it is not ready in time the car comes out in the same place and tries again.
**Shops.** `cache/venue/build/stores/catalogue.json` (34 kinds: size, reach on the pavement, light, places, staff positions), placed list `<world>/<slug>/shops.json` `{kind,x,y,z,yaw}`.
**Sound.** Off, nothing exists: no player, no decoded file, no bus, no effect, no `_process`. The panel's switch (and a pause) fades: 4 s in the first time, 1.2 s later, 0.5 s out, through an amplifier effect that glides (a bus volume jumps). Then buses `venue_engine road weather place sea events`; files are read in a thread. `core/wallpaper.gd` calls `hold(paused)` and sets `quiet` and `engine_share`.
Bus `sea` is panned toward the shore. Miami: decks overhead and under the tyres from `godot/sound_decks_miami.json` (made by `sound_decks.py` from the laser scan), surf from the sea's own depth map (`ocean._px`, `_bed_im`, `_open_im`), crowd and music by street and hour (`STREETS`), gulls near water by day, crickets on warm nights.
**What moves.** The nearest five cars and everything that a node of the group `sounding` returns from `heard()`: `[[key, place in world metres, kind, siren, event id]]` (`cast/events.gd`: visiting cars, police, ambulance, boats, aircraft; `cast/street.gd`: loudspeakers). `MOTORS` says how each kind sounds and how far it carries. Pan by Godot, Doppler by `Mover` (from the gap to the camera, so that a new world origin is no jump). What is taken out of the picture drives on by ear and fades in 9 s.
**Thunder and fireworks** come from `cast/heavens.gd` `due()`, bangs of wrecks from `events.gd` `bangs`; the rest of the moments from `CUES` when they are first seen.
`tests/listen.gd` records set situations without a city, `tests/listen.py` measures them; `sounds.py` measures the library; `tests/mix.gd` records the app itself; logic: `Runtime/app/tests/sound.gd`. `install.sh --build sounds` makes only the sounds, and does so by itself when their recipe changed.

**Landmarks.** `assets/landmarks/<kind>.scn` (17: stepped tower, screen towers, theatre, suspension bridge; dome church, amalfi church; quay house, fish racks; gothic block and tower, courthouse, station, clock tower, press building; super tower), three levels by distance, sizes in `catalogue.json`.
A place track sets them down in `<world>/<slug>/landmarks.json` `{"landmarks": [{kind, x, y, z, yaw, scale}]}` (Godot metres of the place, middle of the front) and removes the ordinary house there. Nothing is placed yet.
**Set drives.** The car keeps to the place's set drive until it has to leave for the tunnel, takes the nearest portal, and joins the next place's drive from that place's portal.

Tests: `tests/schedule.gd`, `tests/logbook.gd`, `tests/passage.gd` (needs two worlds), `tests/mix.gd`, pictures `tests/shopview.gd`.

## Known limits
- Sound was never heard by anyone. Measured: no clipping, peaks below -3.9 dBTP, no hard loop seams. Likely to sound electronic: the lifted-foot engine layers (`engine_mid_lift`: two thirds of the energy in one tone), `engine_mid`, `van_door_soft`, `boat_pass`.
  Whether the engine sounds like a flat-six, whether loops are noticed, whether the level is right beside other work: only ears can tell. Tunnel echo is Godot's reverb set to the decay times of `Audio/` impulse responses, not the responses themselves (the engine has no convolution).
- Shops have no staff or guests. Sign lettering on the kit's landmark buildings is missing (it was Blender text).
- The land around a mouth is the kit's own hill, wall or building; it is not blended into the place's terrain.
- Lamps, probe and glare levels in tunnels are judged on a software rasteriser. Frame times on the Mac are unknown; while the next place loads both places are in memory (budget: 60 % more).
- Traffic-side change at Tokyo: the car keeps its line through the join and changes lane after it; oncoming traffic behind a partition (as in the films) is not built.
