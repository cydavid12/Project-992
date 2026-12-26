READY 65bc54b
# Job events (branch fin/events, origin/main of 26 December 09:09 merged in)
**Missing or not connected in Miami, by how much the owner would notice**
1. The morning app needs `Runtime/cast/install.sh miami` AFTER the city is built: it makes people, boats, aircraft, wrecks and `cast.p9ca` (roofs, water, pavements). Without it no pedestrians, no parked cars, no street shows and about half of the moments; the scheduler leaves those out by itself, nothing breaks. New in the list: `boat_yacht boat_fishing airship pigeon_flock`. Wrecks used to fail without a word where python has no openvdb: cured.
2. Constant small bay life (`cast/miami.gd`: gulls, pelicans, skiffs, joggers) stays OFF: its bodies are boxes. No joggers, no scooters on the pavement.
3. Buskers, beach volleyball, weddings and yoga SLEEP: the new people (job people) have not learnt those motions yet; the shows stay away by themselves and come back when the cast has clips named act_guitar, act_dig, act_vows, act_yoga. `cast/export/acts.py` holds them as made for the old mannequins. Dancers, police stops, food trucks, film and photo shoots, markets, beach parties and cars at the kerb play with the new people.
4. Police and ambulance have lights but no siren: that sound was never made.
5. Birthday (`core/birthday.gd`) has logic and a test, but nobody calls it, and since the menu went there is no place to type the date.
6. Stand-ins: the banner plane is the seaplane, "flamingos" are gulls in pink, the lowrider is a hopping sedan, all sports cars are one model (job cars), so "convertible alongside" is a coupe.
7. The black car of another city never comes back in a Miami-only app.

**Found and cured**
- Every rare moment came once per start of the app and never again. Boats and dolphins were announced between the houses of Brickell and Wynwood (stretches of an older drive), found no water and were lost.
- The camera looks 15 degrees to the right of our way; everything was placed round the way. Helicopter in the picture 45 s instead of 15, seaplane 38 instead of 11, banner 71 instead of 12.
- Passing cars drove 3.3 m beside us whether a lane was there or not, and could touch the Porsche. Now only in a real lane; they stay behind if it ends.
- Light bars were inside their own box: invisible. Feast-day lights hung only across streets narrower than 60 m: now on the roof edges, one draw. Looking for a place ran in every picture over 5,700 roofs: now in cells, three times a second.
- `street.gd` (shows beside the street) was never called: connected, and moved over to the new people. "Fewer extras" on battery or heat had no effect: connected.
- 30 new moments, among them police chase, motorcade, night race, underglow, bikers, cyclists, banner plane, airship, helicopter with a search light, powerboats, fireworks (Friday, Saturday, feast days), drone show, searchlights.

**Tests** (roads and roofs of the real city, no drawing)
- `Runtime/app/tests/events_play.gd`: 61 of 61 begin, are seen, end, are cleared away; nearest to the Porsche 1.2 m. That run was on the code before the cars merge; after the merges 15 of 15 (all kinds of car scenes, wrecks, dolphins) and again 10 (boats, plane, feast lights) passed.
- `Runtime/director/tests/events_rate.gd`, 100 laps: one every 141 s on average, 86 % within three minutes, nothing twice within an hour, big ones 0.7 a lap, 24 wrecks in all; 6 of 1294 waits over ten minutes, the longest 21 (rain).
- `street_shows.gd -- --real` (14 laps, places of the real city, new people): all passed, nine kinds of show play, 213 in all, four sleep. `tests/crowd.gd` 8, 0 failed. `tests/run.gd` 231 checks, 1 failed: skyline is not plugged in here. `miami_show.gd` has the same 27 failures before and after: it still expects the life that is switched off.
- After a new drive or city: `events_play.gd -- --scan=Runtime/cast/godot/spots/miami.json`.

**Cost**: with nothing on, five of six pictures skip the look along the way. A moment is 1 to 5 cars or one actor; sky shows 1 draw (260 to 3240 sprites), feast lights 1 draw (612), police 2 decals and 1 lamp without shadow. No new passes. Milliseconds measured here (up to 60 for one picture when a scene begins, machine overloaded) prove nothing; look at the Mac's log.
**Seen as pictures** (stand-in sea and car, not the city): police, underglow, drone show, helicopter light in Handoff/renders/events; banner plane, bikers, birds, fireworks looked at, not kept.
**NOT checked**: the Mac, the built city, any street show or feast light as a picture, rainbow, waterspout, rocket, boats, dolphins as pictures. Heat lightning was too weak in the sky; made stronger, not looked at again. FEATURES.csv is NOT changed: these are tests without pictures, the lead decides.
**Lines in files of others**: `core/wallpaper.gd` (1), `venue/sound.gd` (cues), `world_director.gd` (metres along the drive), `cast/export/{actors,places}.py`.
**Switch off**: `CastStreet.ON = false`; all moments: `core.events.next_t = INF`; one: `"off": "why"` in SCENES.
