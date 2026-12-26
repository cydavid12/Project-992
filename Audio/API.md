# Sound library
`python3 Audio/synth.py` writes 88 entries (85 files, 48 kHz, 16 bit) to `cache/audio` and rewrites `Audio/manifest.json`. `python3 Audio/check.py` measures the files. numpy only, Python 3.9+, same seed gives the same sounds. A build that was cut short, or where one recipe changed, makes only the rest (`cache/audio/.made`).
Code: `snd_core` (filters, grains, moving sources), `snd_engine`, `snd_road` (tyres, wind, rain, thunder, tunnels), `snd_places`, `snd_events`; engine layer table in `recipe.json`.

## Manifest
- `layers`: everything the app loads today, same ids and fields. `amb_city`, `amb_nature` and `amb_coast` now point to the New York, Norway and Amalfi beds.
- `extra_layers`: same fields, ignored by today's app. **Load on demand**: all of them take about 310 MB as floats in the mixer (`layers` takes 119 MB); one place bed takes 23 MB. Never load all ten.

| Group | Ids in `extra_layers` |
|---|---|
| Engine | `engine_{r1600,low,r3500,mid}_cruise`, `engine_crackle_{a,b,c}`, `engine_upshift` |
| Road | `road_dry_slow` `road_snow` `road_cobbles` `road_coarse` `deck_joint_thump` |
| Weather | `rain_glass` `rain_roof` `rain_steel_drum` `drip_sparse` `wiper_sweep` `thunder_near` `thunder_far` |
| Tunnels | `ir_tiled` `ir_rock` `ir_brick` `ir_steel` `ir_gallery` `ir_timber` (concrete is `ir_tunnel`) |
| Places | `place_<location id>`, 60 s loops, texture only; free of hour, season and rain |
| Moving events | `helicopter_pass` `jet_pass` `boat_pass` `supercar_oncoming` `supercar_overtake` (and `evt_train_pass`) |
| Still events | `train_horn` `car_horn_far` `ship_horn_far` `gulls_far` `whale_breath` `wing_flap_far` `avalanche_rumble` `firework_near` `firework_far` `tyre_screech` `crash_metal` `crash_glass` `cowbells_far` `clock_strike` `footsteps_wet` `soft_crossing_tone` `van_door_soft` `shutter_soft` `rail_joint_clack` |
| Loops | `indistinct_murmur` `water_lap_soft` |
| Miami (`snd_miami`) | loops `surf_near` `surf_far` `deck_above` `crowd_street` `club_far` `insects_night` `veh_petrol` `veh_diesel` `veh_moto` `veh_exotic`; events `gull_laugh_{a,b,c}`; `thunder_mid` `thunder_mid_b` `thunder_roll` are in `snd_road`. `place_miami` no longer contains surf |
| Movers (`snd_movers`) | dry loops that the app places in the world, with distance, direction and Doppler worked out there: `siren_police` `siren_ambulance` `heli_loop` `prop_loop` `boat_loop` `jet_loop` `speaker_music`; `snd_rail`: `train_engine` `train_wheels` `metro_loop` `crossing_bell` `skid_loop` |

`aliases` lists other names used by the location files.

## Fields
- **Still event** seen at time `T`, `m` metres away: start at `T + m/340 - sync_s`, gain `distance_m/m` clamped 0.3-2. The file already has the air absorption of `distance_m`.
- **Moving event**: start `sync_s` before the closest approach is seen. Delay, Doppler and level are inside; do not add them again. Pan is right-hand; swap channels for the left (`supercar_oncoming` is already left).
- **Road**: `gain_law`, `rate_law`, `ref_speed_mps`, `speed_range_mps`. Above 13 m/s use only `road_dry`; below, cross over to `road_dry_slow`.
- **Joint**: rate = v/20, so the rear axle follows at the right gap.

## Engine and the speed track
Every engine loop is whole engine cycles with cylinder 1 at frame 0. For each track sample:
`rate = rpm / layer.rpm`, `gain = trapezoid(rpm, blend_rpm) * trapezoid(throttle, blend_throttle)` (the app's `trapezoid`). Without `blend_throttle` (today's director) it mixes full load and lift only. The rpm must fall over about 0.1 s in a shift; the director cuts torque by 7 dB for 90 ms. Trigger `engine_upshift` with that cut, and a random `engine_crackle_*` 0.05-0.4 s after throttle falls from above 0.6 to below 0.1 above 3500 rpm. Start `engine_startup` alone and cross to `engine_idle` in its last 0.12 s.

Example, thunder 900 m away at t = 12 s:
```swift
let e = extra["thunder_near"]!                 // distance_m 200, sync_s 0.03
at(12 + 900.0 / 340 - e.sync_s) { gain["thunder_near"] = Float(max(0.3, min(2, e.distance_m / 900))); mixer.trigger("thunder_near") }
```
Beyond about 1500 m use `thunder_far`.

## Report
**Measured, never heard by anyone.** 156 MB (149 MiB), slightly over the 150 MB target because ten 60 s stereo beds alone are 115 MB. 43-45 s to generate on 4 cores, about 0.5 GB per process.
- `check.py` passes: peaks, DC, seams, Doppler (0.02% from the formula), 6-8 dB shift dips, no hole in rpm sweeps. The app's `testSound` passes on Linux, but only in a copy with one line added: on main MacApp does not compile (`ShowDirector.swift:22` lacks `.event`).
- The old low-rpm engine was close to an oscillator. Now: six cylinders with their own pipes, seven rpm points. `engine_mid_lift` still has 66% of its energy in one partial: the likeliest to sound electronic.
- Expected spectra come from exhaust physics, not from a recording.
- Weak: supercars use the same flat-six; voices and gulls are simple; helicopter and jet are mono; the city beds have similar spectra.
- Not made: snowplough, cable hum, bus, coach, bridge deck hum, distant diesel.
- `extra_layers` still has to be wired into the app; today's app plays only `layers`.

## Status: paused by the coordinator, 2026-12-24
Done: all four deliverables, checks and this document. Next: the user's listening pass, then fix what sounds wrong (`engine_mid_lift` first); wire `extra_layers` into the app (its owner); make the sounds under "Not made"; trim about 6 MB if 150 MB is strict.

## Listening list (about 10 minutes)
1. `engine_idle`, `engine_startup`: a car, or a drum machine?
2. `python3 Audio/check.py drive --demo`, then `cache/audio/demo/*.wav`: shifts, lift, cruise; any organ or buzz tone?
3. `engine_mid_lift` alone, then `engine_crackle_b`.
4. `supercar_oncoming`, `supercar_overtake`.
5. `road_wet`, `road_snow`, `road_cobbles`: right surface without being told?
6. `place_amalfi`, `place_iceland`, `place_tokyo`, looped: is a repeat noticeable?
7. `thunder_near`, `avalanche_rumble` (use headphones; laptops lose the bass).
8. `gulls_far`, `whale_breath`, `indistinct_murmur`, `tyre_screech`: the riskiest fakes.
