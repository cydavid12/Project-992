READY ed5ed90
# Job events, second round (branch fin/events, on fin/next fcfbee0)
Everything measured without pictures, on the roads, traffic and houses of the real city. Not on the Mac, no picture looked at. "Readable" = at least 40 of 2940 points wide, inside the lens, no house in between.

## Open, read first
1. **Accidents (junction_bump, supercar_spin, load_shed) are half finished.** They now happen in view (earlier "0.0 s": the test did not know the wrecks, it saw nothing at all; and the blow could come 260 m away). But a bump often finds no place: over all versions of the night 4 bump tries played and about 18 found no place within ten minutes; those give the turn back, which harms nothing. After the last rules (nearer, not too far beside us, Porsche eases off 2.5 s before, traffic scan in all lanes) the machine was too full: **no accident of the last version has been seen to the end**, only recovery_truck (passed, 11.7 s). Next step: `tests/crash_city.gd -- --n=24` on a free machine.
2. Whole laps with events coming by themselves (new `tests/events_lap.gd`): one full lap at 21:00, before the last changes: 24 moments, 18 well seen, 1 (fireworks) not measured there, 2 found no place, 3 hardly seen, none touched the Porsche, nothing left behind. The cures for those five are in, the lap was not finished again.
3. The table is made of each event's latest run; most ran before the last commits, only what was changed ran again.
4. A wedding never came in 14 laps of the street show test (3 places in the city, few hours a week): that test still says FAIL for it. Not solved. Birthday drones play, but nobody can type the date.
5. The wreck inside a parked SUV at km 23.63: I did not get it to happen again, so the cure below is reasoned, not proven at that place.

## What is better
- **Places instead of kilometres.** Events ask for a kind of place (water, side street, lane beside us long enough, Ocean Drive, room for a wreck). The old list belonged to an older drive and to the camera of before 26 December: it was up to 180 m off, had a hydrant on a causeway, dolphins 220 m away, pigeons 60 degrees outside the picture. The file now knows its drive; `tools/plug_in.sh` makes it anew when the path changes (10 s). With a file of another drive events look for places by themselves.
- **Chances.** The big ones 0.9 a lap instead of 0.6; an accident of others is due after two hours without one (0.17 a lap offered). Nobody loses his turn at a red lamp. Passing cars come only where the lane beside ours goes on for 110 m; oncoming ones where the road ahead is straight enough. Boats come round into view.
- **Wrecks and things at the kerb** (rule): an accident keeps clear of every painted bay, every parked car of the director and every car or person of a street show, also on the hard shoulder; street shows do not open within 40 m of a wreck. A course whose energy grows is refused.
- Volleyball had vanished (court asked for 9.0 m, reaches 7.86): plays again. Food trucks stood 2.68 m from the middle of our lane: now clear.
- **Parked rare cars**: Ocean Drive 1 in 28 over a day (wanted 25), elsewhere 1 in 100 to 118, Wynwood 1 in 193, never two side by side. They are strewn evenly now instead of by free lots.
- **People in each other** (pairs under 0.36 m in a thousand people, new `tests/pairs.gd`, 12 places, 4 hours): 23.0 before, 4.8 after; another 8 places 20.4 before, 6.3 after. They pass on the right, go behind each other where it is narrow, turn round in time. Same number of people. The walls test that gave 37 to 40 was not run again.

## Cost
People, processor per picture, old and new side by side (a tenth of the pictures under, least disturbed): 1.08 / 1.01, 2.12 / 2.18, 2.20 / 2.02 ms. Paid for by not drawing people more than 14 m behind the lens (fewer triangles too) and less work per person. With a very low sun straight behind us their long shadows are missing. Looking for an accident: middle 0.2 ms, single peaks (machine full). No new draws, textures or passes.

## Every event
Chance per lap from `events_rate.gd` (100 laps, all passed). "By hand" = `events_play.gd`: begins, is seen, ends, is cleared away, nearest to the Porsche 1.2 m.

| event | came in 100 laps, i.e. chance per lap | readable, seconds | result |
|---|---|---|---|
| jet_low | 0.60 | 31.8 | ok, ends, nothing left |
| aircraft_lights | 0.58 | 20.6 | ok, ends, nothing left |
| helicopter_bay | 0.57 | 25.1 | ok, ends, nothing left |
| hypercar_oncoming | 0.54 | 4.9 | ok, ends, nothing left |
| black_car_again | 0.53 | 4.9 | ok, ends, nothing left |
| supercars_oncoming | 0.52 | 4.9 | ok, ends, nothing left |
| supercar_pass | 0.46 | 136.6 | ok, ends, nothing left |
| lowrider | 0.45 | 5.0 | ok, ends, nothing left |
| supercar_falls_behind | 0.44 | 20.6 | ok, ends, nothing left |
| bike_flies_by | 0.44 | 52.7 | ok, ends, nothing left |
| police_crosses | 0.38 | 5.5 | ok, ends, nothing left |
| convertible_alongside | 0.35 | 134.0 | ok, ends, nothing left |
| riders_pass | 0.35 | 108.4 | ok, ends, nothing left |
| supercar_pair | 0.35 | 108.4 | ok, ends, nothing left |
| police_oncoming | 0.32 | 3.3 | ok, ends, nothing left |
| bird_flock | 0.29 | 6.1 | ok, ends, nothing left |
| recovery_truck | 0.28 | 11.7 (last version), 11.9 to 12.7 | ok |
| ambulance_passes | 0.25 | 44.1 | ok, ends, nothing left |
| police_chase | 0.25 | 135.3 | ok, ends, nothing left |
| speedboat | 0.24 | 13.0 | ok, ends, nothing left |
| yacht_passes | 0.24 | 26.7 | ok, ends, nothing left |
| helicopter_light | 0.24 | 7.5 | ok, ends, nothing left |
| police_passes_on_call | 0.22 | 64.0 | ok, ends, nothing left |
| flamingos | 0.22 | 5.9 | ok, ends, nothing left |
| airboat | 0.22 | 14.3 | ok, ends, nothing left |
| seaplane | 0.21 | 21.7 | ok, ends, nothing left |
| headlamp_flash | 0.20 | 7.6 | ok, ends, nothing left |
| neon_wave | 0.20 | 13.5 | ok, ends, nothing left |
| pigeons_up | 0.19 | 3.4 | ok, ends, nothing left |
| classic_cruise | 0.18 | 6.6 | ok, ends, nothing left |
| searchlights | 0.18 | 64.0 | ok, ends, nothing left |
| scooters_beach | 0.16 | 4.9 | ok, ends, nothing left |
| car_meet | 0.16 | 5.1 | ok, ends, nothing left |
| underglow_pass | 0.16 | 27.9 | ok, ends, nothing left |
| roadster_pair | 0.15 | 46.9 | ok, ends, nothing left |
| powerboats | 0.15 | 46.5 | ok, ends, nothing left |
| banner_plane | 0.15 | 13.4 | ok, ends, nothing left |
| hydrant_jet | 0.13 | 23.7 | ok, ends, nothing left |
| fishing_boat_home | 0.13 | 28.7 | ok, ends, nothing left |
| heat_lightning | 0.12 | sky_play.gd | ok (begins, ends, leaves nothing); seconds not measured |
| classic_racer | 0.11 | 4.9 | ok, ends, nothing left |
| blossom_drift | 0.11 | 40.0 | ok, ends, nothing left |
| junction_bump | 0.10 | 2.9, 5.8, 4.3 | in view in 3 of 4 plays; OPEN: often finds no place, last version not proven |
| boat_aground | 0.10 | 7.5 | ok, ends, nothing left |
| motorcade | 0.10 | 5.7 | ok, ends, nothing left |
| cyclists_pack | 0.09 | 12.9 | ok, ends, nothing left |
| night_race | 0.09 | 53.6 | ok, ends, nothing left |
| supercar_convoy | 0.07 | 64.0 | ok, ends, nothing left |
| dolphins | 0.07 | 3.4 | ok, ends, nothing left |
| airship_bay | 0.06 | 10.6 | ok, ends, nothing left |
| supercar_spin | 0.05 | 2.5, 12.4, 2.7, 2.6, 4.8 | in view in 5 of 8 plays; the other 3 (0.8 to 1.9 s of the blow) led to the last rules; last version not proven |
| meteor | 0.05 | 1.0 | ok, ends, nothing left |
| fireworks_bay | 0.04 | sky_play.gd | ok (begins, ends, leaves nothing); seconds not measured |
| drone_show_bay | 0.04 | 93.9 | ok, ends, nothing left |
| rocket_launch | 0.03 | 38.0 | ok, ends, nothing left |
| load_shed | 0.02 | 3.1, 16.4 | in view in 2 of 3 plays (third 2.2 s); last version not proven |
| waterspout | 0.02 | 120.0 | ok, ends, nothing left |
| holiday_lights | 0.02 | 109.5 | ok, ends, nothing left |
| meteor_shower | 0.02 | 6.2 | ok, ends, nothing left |
| partial_rainbow | 0.01 | sky_play.gd | ok (begins, ends, leaves nothing); seconds not measured |
| new_year_fireworks | 0.01 | sky_play.gd | ok (begins, ends, leaves nothing); seconds not measured |
| birthday_drones | 0.00 | 91.9 | ok, ends, nothing left; never by itself: nobody can type the date |
| halloween_lights | 0.00 | 114.8 | ok, ends, nothing left; last week of October only, not met by the 100 laps |
## Tests
Last version: run.gd 300, 0 failed; crowd.gd 12, 0 (new check fails at 30.7 with the old code); events_rate all passed; check_assets passed. A few commits earlier: steady.gd 117, 0; all_scripts 212 scripts and 145 shaders, 0 bad; exotics.gd 245, 0; crash.gd 226, 0; rare_bays.gd (new) all passed; sky_play.gd 15 shows, 0 failed. street_shows.gd --real: 1 FAILED (wedding). steady and all_scripts were started again at the end and did not finish. `plug_in.sh` was not run as a whole, only its new step.
**Tests changed:** exotics.gd has the owner's new shares (1 in 25, 1 in 100). crash_city.gd starts where the app would announce an accident and now also demands that the blow is in view. Tests wait for the worker thread that computes an accident, because time does not run by the clock there.

## For others
- Files of others, few lines: `traffic_sim.gd` and `traffic_sim_next.gd` (one call each, `Rare.lot`), `rare.gd`, `cast.gd`, `street.gd`, `tools/plug_in.sh`. `world_director.gd` not touched.
- Needs no city build. After a new path: `tools/plug_in.sh`, or `godot --headless --path Runtime/app -s tests/events_play.gd -- --scan=$PWD/Runtime/cast/godot/spots/miami.json`.
- Off: `"off": "why"` in SCENES for one event; `Rare.on = false`; people: `HEED := 1e9` (nobody looks out).
