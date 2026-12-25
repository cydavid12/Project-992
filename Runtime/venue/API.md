# Venue (track rt/venue): the ten-place day, tunnels between places, sound, shops, the logbook
Everything comes from the earlier libraries (`World/tunnel*`, `World/stores*`, `Audio/`, `Sources/P992Core`) and is copied into `Runtime/app/venue/` (generated, ignored by git).
```
Runtime/venue/install.sh --build                 # once: assets (about 5 minutes on 4 cores, no Blender), then copy; without --build only the copy
python3 Runtime/venue/shops.py <slug>            # after rt/worldgen's build: choose house fronts (rules: shops_rules.json)
godot --headless --path Runtime/app -s <abs>/Runtime/venue/pack/cut_tiles.gd -- <slug> <abs>/cache/venue      # open the walls in the packed tiles, after EVERY pack
```
**App hooks:** `app_hooks.patch` (main.gd, core/wallpaper.gd, director/world_director.gd). `main.venue` is null when nothing is installed; `--no-venue` turns it off, `--no-sound --no-shops --no-collection` single parts.

| Call or field | Use |
|---|---|
| `venue.place_ego(e)`, `settle(t)`, `frame(e, w, delta)` | per picture: own pose before use, other cars' poses, everything else after car and sky |
| `venue.in_passage()` | the car is on a portal road or in a tunnel: do not treat it as off the map |
| `venue.brings(slug)` | true: a tunnel will bring that place, do not cut. False: cut (first start, sleep over two minutes, no tunnel or no built mouth) |
| `core.host = {place, next, left}` | venue tells the director where to be; empty: the director's own clock |
| `part("collection").menu()` / `pick(id)` | lines and choices for the menu: next place, moon, trip log, moments seen, volume, pace of events |
| group `event_player`, method `showing()` -> `[{id, t0}]` | who draws an event says so here; only that counts as seen |
| settings `place`: `auto`, a slug, `trip` | the clock, one place, all built places in turn (6 minutes each) |

**Tunnels.** `godot/link.gd` one half, `journey.gd` the drive through. Portals come from the director's graph (`portal_out`, `portal_in`, 180 m straight). The bore starts 40 m in; the shape follows lanes and slope of the road.
The next place (road graph and tiles) loads hidden while the car drives to the tunnel; at the join, in the unlit middle, the app changes world. When it is not ready in time the car comes out in the same place and tries again.
**Shops.** `cache/venue/build/stores/catalogue.json` (34 kinds: size, reach on the pavement, light, places, staff positions), placed list `<world>/<slug>/shops.json` `{kind,x,y,z,yaw}`.
**Sound.** Buses `venue_engine road weather place events`; off until the menu's Sound is on. `sounds.py` measures the library, `tests/mix.gd` records the app's real output.

Tests: `tests/schedule.gd`, `tests/logbook.gd`, `tests/passage.gd` (needs two worlds), `tests/mix.gd`, pictures `tests/shopview.gd`.
