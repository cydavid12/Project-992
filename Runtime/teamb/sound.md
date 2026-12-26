# sound: hand-in (branch fin/sound, origin/main with accidents and trains merged)
READY a6e666c

**Better**
- Sirens (police, ambulance) come from the vehicle: Doppler, direction, distance (gone at 520 m). What leaves the picture drives on by ear and fades in 9 s. Doppler is worked out in `sound.gd`; Godot's own took each new world origin for a jump and did not know that we drive too.
- The same way: visiting sports cars, motorcycles, helicopter, seaplane, airship, airliners, boats, the nearest five cars, loudspeakers of dancers and beach party, trains (engine, wheels, metro), crossing bell, horn (long, long, short, long), sliding tyres and impacts of live accidents (`struck`).
- Five recordings of thunder by distance, each at its own delay; firework bangs vary. Rain also on the car's roof. Underpass echo, deck joints, surf, crowd, gulls, crickets: from the old commit, finished.
- **Found**: the surf called a function the sea no longer has; every picture would have failed with sound on. Switching off let out one loud splinter. macOS has no `timeout`, so `install.sh --build` packed nothing there, silently.
- Off (default): no bus, effect, player, file or `_process` (tested). On: fades 4 s the first time, then 1.2 s; off and pause 0.5 s. Files are read in a thread.

**Measured** (movie mode, real mixer output, default level; `Handoff/renders/sound/measured.jpg`; `Runtime/venue/tests/listen.sh <folder>`)
| | LUFS | loudest 0.4 s | peak dBTP |
|---|---|---|---|
| standing | -34.0 | -33.0 | -19 |
| 11 / 18 / 29 / 41 m/s | -30.8 / -28.3 / -23.7 / -23.5 | -30.2 / -27.9 / -23.1 / -22.7 | -13 at most |
| full throttle | -23.3 | -21.3 | -12 |
| heavy rain; thunder 2.2 km | -26.5; -29.1 | -25.8; -26.8 | -13 |
| siren towards us; overtaking | -29.6; -28.5 | -23.1; -21.8 | -12 |
| Ocean Drive at night; train beside us | -32.3; -28.5 | -30.7; -23.5 | -12 |
Music is about -14. I raised the level by 8 dB (cruise was -38). Middle of the spectrum 520 Hz standing, 620, 930, 1050, 1130 Hz at 11, 18, 29, 41 m/s.
Clicks: 24 situations, no jump over 3.7 times its surroundings; the few reported (3.0 to 3.7) are in idle and firework scenes, probably exhaust pulses and bangs. The search finds steps of 2 to 5 % of full scale; in loud noise (29 m/s and faster, rain, thunder) it finds none up to 5 %, so there it proves nothing. Loop junctions of the library: none stands out.

**Cost** on: 0.24 to 0.5 ms script a picture here, about 3 % of one core with mixing and recording. No drawing. 46 MB in the app.

**Tests** `sound.gd` 1010, `run.gd` 297, `steady.gd` 117, `reactions.gd` 23, `sky_play.gd` 15 shows: 0 failed. `all_scripts.sh` 203, all load. `check_assets.py` passed. `events_play.gd --ears`: police, ambulance, crossing police, supercar, motorcade passed. `mix.gd`: 25 s of the real app without a city.
**Failing, not from here**: `panel.gd` 5 of 46 (its paper main has no `covered`, new in main's wallpaper.gd). `events_play.gd` junction_bump, supercar_spin "seen 0.0 s", also without `--ears`; the impact was heard in junction_bump, not in supercar_spin.

**Build** `Runtime/venue/install.sh --build sounds` (python3 with numpy, scipy; Godot): 45 s on a free 4-core machine by the old note; here, starved, 14 minutes for the last part. An interrupted build goes on. Landmarks and stores packed here (2 min processor). `tunnels` was NOT built: first `Tools/fetch_polyhaven.py` and `World/terrain_fetch_assets.py`. No city build needed.

**NOT checked** No ear has heard any of it. No Mac: device, bash 3.2, build time, a change of headphones. `Runtime/venue/miami/build.py` through the new install.sh. Trains in the running city (logic and recording only).
**Still fake** Everything is synthesis. Voices, gulls and boats are simple; engine_mid, propeller and boat hold about half their energy in one tone. Sports cars share one engine sound.
**Events without a sound**: cyclists, recovery lorry, falling cartons, rocket, New Year's crowd, parked exotics, buskers (asleep); lights, rainbow, meteors, drones, searchlights, petals are silent on purpose.
**Off** panel switch, or `--no-sound`.
**Files of others** `core/wallpaper.gd`, `cast/godot/events.gd` (heard, bangs), `street.gd`, `sky_plan.gd` (thunder), `tests/events_play.gd` (`--ears`).
